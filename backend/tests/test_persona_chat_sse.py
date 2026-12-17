import json
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.adapters.llm.personas import OpenAICompatiblePersonaChatAdapter
from app.main import create_app
from app.personas.application import Citation, PersonaProfile, PersonaReply
from app.personas.domain import MAX_CHAT_QUERY_CHARS, RetrievedFact
from app.personas.infrastructure import FakePersonaChatAdapter
from app.personas.router import get_persona_chat_port


def _parse_sse_events(raw_body: str) -> list[dict[str, Any]]:
    """Parse standard SSE `data: <json>\\n\\n` frames into JSON objects."""
    events: list[dict[str, Any]] = []
    for block in raw_body.strip().split("\n\n"):
        if not block.strip():
            continue
        data_lines = [line[len("data: ") :] for line in block.splitlines() if line.startswith("data: ")]
        if data_lines:
            events.append(json.loads("\n".join(data_lines)))
    return events


def test_chat_stream_returns_sse_events_with_offline_fake_default(monkeypatch: Any) -> None:
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    app = create_app("sqlite+pysqlite:///:memory:")
    client = TestClient(app)

    response = client.post(
        "/personas/persona-1/chat/stream",
        json={"user_message": "Tell me about your favorite memory"},
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")

    events = _parse_sse_events(response.text)
    event_types = [ev["type"] for ev in events]
    assert event_types[0] == "status"
    assert "delta" in event_types
    assert event_types[-1] == "done"

    delta_text = "".join(ev["delta"] for ev in events if ev["type"] == "delta")
    done_event = events[-1]
    assert delta_text == done_event["reply"]["text"]
    assert "Tell me about your favorite memory" in done_event["reply"]["text"]
    assert isinstance(done_event["reply"]["cited_fact_ids"], list)
    assert isinstance(done_event["reply"]["tool_calls_made"], list)
    assert done_event["reply"]["citations"] == []
    assert done_event["reply"]["insufficient_evidence"] is True


@pytest.mark.parametrize(
    ("persona_id", "payload"),
    [
        ("persona-1", {"user_message": ""}),
        ("persona-1", {"user_message": "   \t\n  "}),
        ("persona-1", {"user_message": "a" * (MAX_CHAT_QUERY_CHARS + 1)}),
        ("persona-1", {"user_message": "hello", "extra": "forbidden"}),
        ("persona-1", {"user_message": 123}),
        ("bad..id", {"user_message": "hello"}),
        ("   ", {"user_message": "hello"}),
        ("a" * 65, {"user_message": "hello"}),
        ("bad id", {"user_message": "hello"}),
    ],
)
def test_chat_stream_rejects_invalid_input_with_422(
    monkeypatch: Any,
    persona_id: str,
    payload: dict[str, Any],
) -> None:
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    app = create_app("sqlite+pysqlite:///:memory:")
    client = TestClient(app)

    response = client.post(f"/personas/{persona_id}/chat/stream", json=payload)

    assert response.status_code == 422


def test_chat_stream_uses_injected_persona_chat_port() -> None:
    class StubChatPort:
        async def generate_reply(
            self,
            profile: PersonaProfile,
            facts: list[RetrievedFact],
            user_message: str,
        ) -> PersonaReply:
            return PersonaReply(
                text=f"Injected reply for: {user_message}",
                citations=[Citation(chunk_id="fact-42", quote="Remembered the lake.")],
                insufficient_evidence=False,
                tool_calls_made=["search_persona_memory"],
            )

    app = create_app("sqlite+pysqlite:///:memory:")
    app.dependency_overrides[get_persona_chat_port] = lambda: StubChatPort()
    client = TestClient(app)

    response = client.post(
        "/personas/alice-1/chat/stream",
        json={"user_message": "Remember the lake?"},
    )

    assert response.status_code == 200
    events = _parse_sse_events(response.text)
    done_event = next(ev for ev in events if ev["type"] == "done")
    assert done_event["reply"]["text"] == "Injected reply for: Remember the lake?"
    assert done_event["reply"]["cited_fact_ids"] == ["fact-42"]
    assert done_event["reply"]["citations"] == [
        {"chunk_id": "fact-42", "quote": "Remembered the lake."}
    ]
    assert done_event["reply"]["insufficient_evidence"] is False
    assert done_event["reply"]["tool_calls_made"] == ["search_persona_memory"]
    assert any(ev["type"] == "tool_call" and ev["tool"] == "search_persona_memory" for ev in events)


def test_get_persona_chat_port_switches_by_llm_api_key(monkeypatch: Any) -> None:
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    assert isinstance(get_persona_chat_port(), FakePersonaChatAdapter)

    monkeypatch.setenv("LLM_API_KEY", "sk-test-configured-key")
    port = get_persona_chat_port()
    assert isinstance(port, OpenAICompatiblePersonaChatAdapter)


def test_chat_stream_emits_redacted_error_event_on_failure(monkeypatch: Any) -> None:
    monkeypatch.setenv("LLM_API_KEY", "custom-secret-value-999")

    class FailingChatPort:
        async def generate_reply(
            self,
            profile: PersonaProfile,
            facts: list[RetrievedFact],
            user_message: str,
        ) -> PersonaReply:
            raise RuntimeError(
                "Upstream failed with key custom-secret-value-999 and sk-live-secret123456 token=my-secret-tok"
            )

    app = create_app("sqlite+pysqlite:///:memory:")
    app.dependency_overrides[get_persona_chat_port] = lambda: FailingChatPort()
    client = TestClient(app)

    response = client.post(
        "/personas/alice-1/chat/stream",
        json={"user_message": "Trigger error"},
    )

    assert response.status_code == 200
    assert "custom-secret-value-999" not in response.text
    assert "sk-live-secret123456" not in response.text
    assert "my-secret-tok" not in response.text
    assert "Traceback" not in response.text

    events = _parse_sse_events(response.text)
    assert events[0]["type"] == "status"
    assert events[-1]["type"] == "error"
    assert all(ev["type"] != "done" for ev in events)
    assert events[-1]["detail"] == "Chat streaming failed"


def test_chat_stream_uses_live_stream_reply_for_openai_compatible_adapter() -> None:
    import json

    import httpx2
    from pydantic import SecretStr

    from app.adapters.llm import (
        OpenAICompatibleLLMClient,
        OpenAICompatiblePersonaChatAdapter,
    )

    def handler(request: httpx2.Request) -> httpx2.Response:
        lines = [
            f"data: {json.dumps({'choices': [{'delta': {'content': 'Warm '}}]})}\n\n",
            f"data: {json.dumps({'choices': [{'delta': {'content': 'memory.'}}]})}\n\n",
            "data: [DONE]\n\n",
        ]
        return httpx2.Response(
            200,
            content="".join(lines).encode("utf-8"),
            headers={"Content-Type": "text/event-stream"},
        )

    llm_client = OpenAICompatibleLLMClient(
        base_url="https://openrouter.ai/api/v1",
        api_key=SecretStr("sk-test"),
        model="google/gemini-2.5-flash",
        transport=httpx2.MockTransport(handler),
    )
    adapter = OpenAICompatiblePersonaChatAdapter(llm_client)

    app = create_app("sqlite+pysqlite:///:memory:")
    app.dependency_overrides[get_persona_chat_port] = lambda: adapter
    client = TestClient(app)

    response = client.post(
        "/personas/alice-1/chat/stream",
        json={"user_message": "Tell me something"},
    )

    assert response.status_code == 200
    events = _parse_sse_events(response.text)
    assert [ev["type"] for ev in events] == ["status", "delta", "delta", "done"]
    assert events[1]["delta"] == "Warm "
    assert events[2]["delta"] == "memory."
    assert events[3]["reply"]["text"] == "Warm memory."
