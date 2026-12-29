import asyncio
import json

import httpx2
import pytest
from pydantic import SecretStr

from app.adapters.llm import (
    LLMEmptyResponseError,
    LLMNonRetryableError,
    OpenAICompatibleLLMClient,
    OpenAICompatiblePersonaChatAdapter,
)
from app.personas.application import PersonaProfile, PersonaToolDispatcher
from app.personas.domain import RetrievedFact
from app.personas.infrastructure import (
    FakePersonaMemoryAdapter,
    FakePersonaReactionsAdapter,
)


def _sse_response(*deltas: str, status_code: int = 200) -> httpx2.Response:
    lines = [
        f"data: {json.dumps({'model': 'google/gemini-2.5-flash', 'choices': [{'delta': {'content': d}}]})}\n\n"
        for d in deltas
    ]
    lines.append("data: [DONE]\n\n")
    return httpx2.Response(
        status_code,
        content="".join(lines).encode("utf-8"),
        headers={"Content-Type": "text/event-stream"},
    )


def test_stream_chat_completion_yields_deltas_and_retries_transient_error() -> None:
    attempts = 0
    seen_stream_flags: list[bool] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        nonlocal attempts
        attempts += 1
        body = json.loads(request.content.decode("utf-8"))
        seen_stream_flags.append(bool(body.get("stream")))
        if attempts == 1:
            return httpx2.Response(503, json={"error": "temporary"})
        return _sse_response("Hello, ", "world!")

    async def noop_sleep(_delay: float) -> None:
        return None

    client = OpenAICompatibleLLMClient(
        base_url="https://openrouter.ai/api/v1",
        api_key=SecretStr("sk-test"),
        model="google/gemini-2.5-flash",
        max_retries=1,
        transport=httpx2.MockTransport(handler),
        sleep_fn=noop_sleep,
    )

    async def collect() -> list[str]:
        return [chunk async for chunk in client.stream_chat_completion([{"role": "user", "content": "Hi"}])]

    chunks = asyncio.run(collect())
    assert chunks == ["Hello, ", "world!"]
    assert attempts == 2
    assert seen_stream_flags == [True, True]


def test_stream_chat_completion_fails_immediately_on_401_and_rejects_empty() -> None:
    def handler_401(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(401, json={"error": "unauthorized"})

    client_401 = OpenAICompatibleLLMClient(
        base_url="https://openrouter.ai/api/v1",
        api_key=SecretStr("sk-bad"),
        model="google/gemini-2.5-flash",
        transport=httpx2.MockTransport(handler_401),
    )

    async def run_401() -> None:
        async for _ in client_401.stream_chat_completion([{"role": "user", "content": "Hi"}]):
            pass

    with pytest.raises(LLMNonRetryableError):
        asyncio.run(run_401())

    client_empty = OpenAICompatibleLLMClient(
        base_url="https://openrouter.ai/api/v1",
        api_key=SecretStr("sk-test"),
        model="google/gemini-2.5-flash",
        transport=httpx2.MockTransport(lambda _r: _sse_response()),
    )

    async def run_empty() -> None:
        async for _ in client_empty.stream_chat_completion([{"role": "user", "content": "Hi"}]):
            pass

    with pytest.raises(LLMEmptyResponseError):
        asyncio.run(run_empty())


def test_persona_chat_adapter_stream_reply_runs_tools_then_streams_plain_text() -> None:
    call_count = 0
    seen_payloads: list[dict[str, object]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        nonlocal call_count
        call_count += 1
        body = json.loads(request.content.decode("utf-8"))
        seen_payloads.append(body)
        if call_count == 1:
            return httpx2.Response(
                200,
                json={
                    "model": "google/gemini-2.5-flash",
                    "choices": [
                        {
                            "message": {
                                "role": "assistant",
                                "content": None,
                                "tool_calls": [
                                    {
                                        "id": "call_1",
                                        "type": "function",
                                        "function": {
                                            "name": "search_persona_memory",
                                            "arguments": json.dumps({"query": "tea", "limit": 2}),
                                        },
                                    }
                                ],
                            }
                        }
                    ],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 5},
                },
            )
        return _sse_response("I loved ", "evening tea.")

    client = OpenAICompatibleLLMClient(
        base_url="https://openrouter.ai/api/v1",
        api_key=SecretStr("sk-test"),
        model="google/gemini-2.5-flash",
        transport=httpx2.MockTransport(handler),
    )
    dispatcher = PersonaToolDispatcher(
        memory_port=FakePersonaMemoryAdapter(
            facts=[RetrievedFact(fact_id="f1", persona_id="alice", content="Loves evening tea", score=0.9)]
        ),
        reactions_port=FakePersonaReactionsAdapter(),
    )
    adapter = OpenAICompatiblePersonaChatAdapter(client, tool_dispatcher=dispatcher, max_tool_rounds=1)
    profile = PersonaProfile(tone="warm", vocabulary_notes=["gentle"], boundaries=["stay grounded"])

    async def collect() -> list[dict[str, object]]:
        return [
            ev
            async for ev in adapter.stream_reply(profile, [], "Tell me about tea", persona_id="alice")
        ]

    events = asyncio.run(collect())
    assert [ev["type"] for ev in events] == ["tool_call", "delta", "delta", "done"]
    assert events[0]["tool"] == "search_persona_memory"
    system_prompt = seen_payloads[0]["messages"][0]["content"]  # type: ignore[index]
    assert "Speech habits: gentle." in system_prompt
    assert "- stay grounded" in system_prompt
    assert "not a question" in system_prompt
    assert "Never invent verifiable specifics" in system_prompt
    assert "ask the other person to remind you" in system_prompt
    assert events[1]["delta"] == "I loved "
    assert events[2]["delta"] == "evening tea."
    assert events[3]["reply"] == {
        "text": "I loved evening tea.",
        "citations": [],
        "insufficient_evidence": False,
        "cited_fact_ids": ["f1"],
        "tool_calls_made": ["search_persona_memory"],
    }
    assert seen_payloads[1].get("stream") is True
    assert "response_format" not in seen_payloads[1]
