import asyncio
import json

import httpx2
from pydantic import SecretStr

from app.adapters.llm import (
    OpenAICompatibleLLMClient,
    OpenAICompatiblePersonaChatAdapter,
)
from app.personas.application import PersonaProfile, PersonaToolDispatcher
from app.personas.domain import RetrievedFact
from app.personas.infrastructure import (
    FakePersonaMemoryAdapter,
    FakePersonaReactionsAdapter,
)


def _ok_response(content: str) -> httpx2.Response:
    return httpx2.Response(
        200,
        json={
            "model": "google/gemini-2.5-flash",
            "choices": [{"message": {"role": "assistant", "content": content}}],
            "usage": {"prompt_tokens": 12, "completion_tokens": 8},
        },
    )


def test_persona_chat_adapter_allows_citations_from_tool_fetched_facts() -> None:
    call_count = 0
    seen_system_prompts: list[str] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        nonlocal call_count
        call_count += 1
        body = json.loads(request.content.decode("utf-8"))
        seen_system_prompts.append(body["messages"][0]["content"])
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
                                        "id": "call_mem_1",
                                        "type": "function",
                                        "function": {
                                            "name": "search_persona_memory",
                                            "arguments": json.dumps({"query": "Revox", "limit": 2}),
                                        },
                                    }
                                ],
                            }
                        }
                    ],
                    "usage": {"prompt_tokens": 12, "completion_tokens": 6},
                },
            )
        return _ok_response(
            json.dumps(
                {
                    "text": "I calibrated the Revox-B77 tape deck.",
                    "citations": [{"chunk_id": "f-tool-1", "quote": "Calibrated Revox-B77"}],
                    "insufficient_evidence": False,
                    "cited_fact_ids": [],
                    "tool_calls_made": [],
                }
            )
        )

    client = OpenAICompatibleLLMClient(
        base_url="https://openrouter.ai/api/v1",
        api_key=SecretStr("sk-test"),
        model="google/gemini-2.5-flash",
        transport=httpx2.MockTransport(handler),
    )
    dispatcher = PersonaToolDispatcher(
        memory_port=FakePersonaMemoryAdapter(
            [
                RetrievedFact(
                    fact_id="f-tool-1",
                    persona_id="default",
                    content="Calibrated Revox-B77 in the studio.",
                    score=0.92,
                )
            ]
        ),
        reactions_port=FakePersonaReactionsAdapter(),
    )
    chat = OpenAICompatiblePersonaChatAdapter(client, max_correction_retries=0, tool_dispatcher=dispatcher)
    profile = PersonaProfile(tone="warm", vocabulary_notes=["precise"], boundaries=["stay grounded"])

    reply = asyncio.run(chat.generate_reply(profile, [], "Tell me about the Revox"))

    assert reply.citations[0].chunk_id == "f-tool-1"
    assert reply.cited_fact_ids == ["f-tool-1"]
    assert reply.tool_calls_made == ["search_persona_memory"]
    assert "<retrieved_fact" in seen_system_prompts[0]
    assert "insufficient_evidence" in seen_system_prompts[0]


def test_persona_chat_adapter_enforces_abstention_when_no_facts_provided() -> None:
    attempts = 0

    def handler(request: httpx2.Request) -> httpx2.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return _ok_response(
                json.dumps(
                    {
                        "text": "I think I visited Rome.",
                        "citations": [{"chunk_id": "f-phantom", "quote": "visited Rome"}],
                        "insufficient_evidence": False,
                        "cited_fact_ids": ["f-phantom"],
                        "tool_calls_made": [],
                    }
                )
            )
        return _ok_response(
            json.dumps(
                {
                    "text": "I do not have enough archived memories to answer that.",
                    "citations": [],
                    "insufficient_evidence": True,
                    "cited_fact_ids": [],
                    "tool_calls_made": [],
                }
            )
        )

    client = OpenAICompatibleLLMClient(
        base_url="https://openrouter.ai/api/v1",
        api_key=SecretStr("sk-test"),
        model="google/gemini-2.5-flash",
        transport=httpx2.MockTransport(handler),
    )
    chat = OpenAICompatiblePersonaChatAdapter(client, max_correction_retries=1)
    profile = PersonaProfile(tone="warm", vocabulary_notes=["gentle"], boundaries=["stay grounded"])

    reply = asyncio.run(chat.generate_reply(profile, [], "Did you visit Rome?"))

    assert attempts == 2
    assert reply.insufficient_evidence is True
    assert reply.citations == []
    assert reply.cited_fact_ids == []
