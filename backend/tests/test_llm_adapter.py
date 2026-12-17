import asyncio
import json
import logging

import httpx2
import pytest
from pydantic import SecretStr

from app.adapters.llm import (
    LLMEmptyResponseError,
    LLMNonRetryableError,
    LLMToolCall,
    LLMTransientError,
    OpenAICompatibleLLMClient,
    OpenAICompatiblePersonaChatAdapter,
    OpenAICompatiblePersonaExtractorAdapter,
)
from app.personas.application import (
    MAX_REPLY_CHARS,
    PersonaChatPort,
    PersonaExtractorPort,
    PersonaProfile,
    PersonaReaction,
    PersonaStructuredOutputError,
    PersonaToolDispatcher,
)
from app.personas.domain import RedactedChunk, RetrievedFact
from app.personas.infrastructure import (
    FakePersonaMemoryAdapter,
    FakePersonaReactionsAdapter,
)


def _ok_response(content: str, model: str = "google/gemini-2.5-flash") -> httpx2.Response:
    return httpx2.Response(
        200,
        json={
            "model": model,
            "choices": [{"message": {"role": "assistant", "content": content}}],
            "usage": {"prompt_tokens": 12, "completion_tokens": 8},
        },
    )


def test_llm_client_sends_max_tokens_timeout_and_logs_safe_metrics(
    caplog: pytest.LogCaptureFixture,
) -> None:
    captured_requests: list[httpx2.Request] = []
    secret_key = "sk-secret-do-not-log-999"  # noqa: S105

    def handler(request: httpx2.Request) -> httpx2.Response:
        captured_requests.append(request)
        return _ok_response("Hello back")

    client = OpenAICompatibleLLMClient(
        base_url="https://openrouter.ai/api/v1",
        api_key=SecretStr(secret_key),
        model="google/gemini-2.5-flash",
        timeout_seconds=15.0,
        connect_timeout_seconds=3.0,
        max_tokens=256,
        transport=httpx2.MockTransport(handler),
    )

    assert client._timeout.connect == 3.0
    assert client._timeout.read == 15.0

    with caplog.at_level(logging.INFO):
        result = asyncio.run(
            client.chat_completion([{"role": "user", "content": "Sensitive prompt text"}])
        )

    assert len(captured_requests) == 1
    req = captured_requests[0]
    assert str(req.url) == "https://openrouter.ai/api/v1/chat/completions"
    assert req.headers["Authorization"] == f"Bearer {secret_key}"
    body = json.loads(req.content.decode("utf-8"))
    assert body["model"] == "google/gemini-2.5-flash"
    assert body["max_tokens"] == 256
    assert "tools" not in body
    assert "tool_choice" not in body

    assert result.content == "Hello back"
    assert result.tool_calls == []
    assert result.input_tokens == 12
    assert result.output_tokens == 8
    assert result.latency_ms >= 0.0

    log_text = caplog.text
    assert "model=google/gemini-2.5-flash" in log_text
    assert "latency_ms=" in log_text
    assert "input_tokens=12" in log_text
    assert "output_tokens=8" in log_text
    assert secret_key not in log_text
    assert "Sensitive prompt text" not in log_text


def test_llm_client_omits_auth_header_for_local_ollama() -> None:
    captured_headers: list[httpx2.Headers] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        captured_headers.append(request.headers)
        return _ok_response("Local reply", model="llama3.2")

    client = OpenAICompatibleLLMClient(
        base_url="http://localhost:11434/v1",
        api_key=None,
        model="llama3.2",
        transport=httpx2.MockTransport(handler),
    )

    result = asyncio.run(client.chat_completion([{"role": "user", "content": "Hi"}]))
    assert result.model == "llama3.2"
    assert "authorization" not in captured_headers[0]


@pytest.mark.parametrize("status_code", [429, 502, 503])
def test_llm_client_retries_transient_http_errors_with_backoff(status_code: int) -> None:
    attempts = 0
    sleep_calls: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleep_calls.append(delay)

    def handler(request: httpx2.Request) -> httpx2.Response:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            return httpx2.Response(status_code, json={"error": "transient"})
        return _ok_response("Recovered")

    client = OpenAICompatibleLLMClient(
        base_url="https://openrouter.ai/api/v1",
        api_key=SecretStr("sk-test"),
        model="google/gemini-2.5-flash",
        max_retries=2,
        backoff_base_seconds=0.5,
        transport=httpx2.MockTransport(handler),
        sleep_fn=fake_sleep,
    )

    result = asyncio.run(client.chat_completion([{"role": "user", "content": "Hi"}]))
    assert result.content == "Recovered"
    assert attempts == 3
    assert sleep_calls == [0.5, 1.0]


def test_llm_client_retries_network_timeout_and_raises_after_exhaustion() -> None:
    attempts = 0
    sleep_calls: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleep_calls.append(delay)

    def handler(request: httpx2.Request) -> httpx2.Response:
        nonlocal attempts
        attempts += 1
        raise httpx2.ReadTimeout("read timed out", request=request)

    client = OpenAICompatibleLLMClient(
        base_url="https://openrouter.ai/api/v1",
        api_key=SecretStr("sk-secret-timeout-key"),
        model="google/gemini-2.5-flash",
        max_retries=2,
        backoff_base_seconds=0.25,
        transport=httpx2.MockTransport(handler),
        sleep_fn=fake_sleep,
    )

    with pytest.raises(LLMTransientError):
        asyncio.run(client.chat_completion([{"role": "user", "content": "Hi"}]))

    assert attempts == 3
    assert sleep_calls == [0.25, 0.5]


@pytest.mark.parametrize("status_code", [400, 401, 403])
def test_llm_client_fails_immediately_on_non_retryable_errors(status_code: int) -> None:
    attempts = 0
    sleep_calls: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleep_calls.append(delay)

    def handler(request: httpx2.Request) -> httpx2.Response:
        nonlocal attempts
        attempts += 1
        return httpx2.Response(status_code, json={"error": "bad request or auth"})

    client = OpenAICompatibleLLMClient(
        base_url="https://openrouter.ai/api/v1",
        api_key=SecretStr("sk-test"),
        model="google/gemini-2.5-flash",
        max_retries=3,
        transport=httpx2.MockTransport(handler),
        sleep_fn=fake_sleep,
    )

    with pytest.raises(LLMNonRetryableError) as exc_info:
        asyncio.run(client.chat_completion([{"role": "user", "content": "Hi"}]))

    assert exc_info.value.status_code == status_code
    assert attempts == 1
    assert sleep_calls == []


def test_openai_compatible_persona_adapters_satisfy_ports() -> None:
    captured_response_formats: list[dict[str, object]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        body = json.loads(request.content.decode("utf-8"))
        captured_response_formats.append(body["response_format"])
        schema_name = body["response_format"]["json_schema"]["name"]
        if schema_name == "persona_profile":
            return _ok_response(
                json.dumps(
                    {
                        "tone": "warm",
                        "vocabulary_notes": ["uses tea metaphors"],
                        "boundaries": ["stay grounded"],
                    }
                )
            )
        return _ok_response(
            json.dumps(
                {
                    "text": "I always loved evening tea.",
                    "cited_fact_ids": ["f1"],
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

    extractor: PersonaExtractorPort = OpenAICompatiblePersonaExtractorAdapter(client)
    chat: PersonaChatPort = OpenAICompatiblePersonaChatAdapter(client)

    chunks = [RedactedChunk(chunk_id="c1", persona_id="alice", speaker="Alice", text="Tea time!")]
    facts = [RetrievedFact(fact_id="f1", persona_id="alice", content="Loves evening tea", score=0.9)]

    async def run() -> tuple[PersonaProfile, str, list[str]]:
        profile = await extractor.extract_profile(chunks)
        reply = await chat.generate_reply(profile, facts, "What did you enjoy?")
        return profile, reply.text, reply.cited_fact_ids

    profile, reply_text, cited_ids = asyncio.run(run())
    assert profile.tone == "warm"
    assert "evening tea" in reply_text
    assert cited_ids == ["f1"]
    assert len(captured_response_formats) == 2
    for fmt in captured_response_formats:
        assert fmt["type"] == "json_schema"
        json_schema = fmt["json_schema"]
        assert isinstance(json_schema, dict)
        assert json_schema["strict"] is True
        assert json_schema["schema"]["additionalProperties"] is False


def test_structured_output_self_correction_on_invalid_json_and_grounding() -> None:
    attempts = 0
    seen_messages: list[list[dict[str, str]]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        nonlocal attempts
        attempts += 1
        body = json.loads(request.content.decode("utf-8"))
        seen_messages.append(body["messages"])
        if attempts == 1:
            return _ok_response("{not valid json")
        if attempts == 2:
            return _ok_response(
                json.dumps(
                    {
                        "text": "I remember Paris.",
                        "cited_fact_ids": ["f-hallucinated"],
                        "tool_calls_made": [],
                    }
                )
            )
        return _ok_response(
            json.dumps(
                {
                    "text": "I always loved evening tea.",
                    "cited_fact_ids": ["f1"],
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
    chat = OpenAICompatiblePersonaChatAdapter(client, max_correction_retries=2)
    profile = PersonaProfile(
        tone="warm",
        vocabulary_notes=["gentle"],
        boundaries=["stay grounded"],
    )
    facts = [RetrievedFact(fact_id="f1", persona_id="alice", content="Loves tea", score=0.9)]

    reply = asyncio.run(chat.generate_reply(profile, facts, "Tell me a memory"))
    assert attempts == 3
    assert reply.cited_fact_ids == ["f1"]
    assert "failed validation" in seen_messages[1][-1]["content"]
    assert "f-hallucinated" in seen_messages[2][-1]["content"]


def test_structured_output_raises_domain_error_on_none_content_after_retries() -> None:
    attempts = 0

    def handler(request: httpx2.Request) -> httpx2.Response:
        nonlocal attempts
        attempts += 1
        return httpx2.Response(
            200,
            json={
                "model": "google/gemini-2.5-flash",
                "choices": [{"message": {"role": "assistant", "content": None}}],
                "usage": {"prompt_tokens": 5, "completion_tokens": 0},
            },
        )

    client = OpenAICompatibleLLMClient(
        base_url="https://openrouter.ai/api/v1",
        api_key=SecretStr("sk-test"),
        model="google/gemini-2.5-flash",
        transport=httpx2.MockTransport(handler),
    )
    chat = OpenAICompatiblePersonaChatAdapter(client, max_correction_retries=1)
    profile = PersonaProfile(
        tone="warm",
        vocabulary_notes=["gentle"],
        boundaries=["stay grounded"],
    )
    facts = [RetrievedFact(fact_id="f1", persona_id="alice", content="Loves tea", score=0.9)]

    with pytest.raises(PersonaStructuredOutputError, match="failed after 2 attempts"):
        asyncio.run(chat.generate_reply(profile, facts, "Hi"))

    assert attempts == 2


def test_structured_output_raises_domain_error_on_length_overflow() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return _ok_response(
            json.dumps(
                {
                    "text": "X" * (MAX_REPLY_CHARS + 1),
                    "cited_fact_ids": ["f1"],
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
    profile = PersonaProfile(
        tone="warm",
        vocabulary_notes=["gentle"],
        boundaries=["stay grounded"],
    )
    facts = [RetrievedFact(fact_id="f1", persona_id="alice", content="Loves tea", score=0.9)]

    with pytest.raises(PersonaStructuredOutputError, match="failed after 2 attempts"):
        asyncio.run(chat.generate_reply(profile, facts, "Hi"))


def test_llm_client_sends_tools_and_parses_tool_calls() -> None:
    captured_bodies: list[dict[str, object]] = []
    tools_schema = [
        {
            "type": "function",
            "function": {
                "name": "search_persona_memory",
                "description": "Search persona memory facts",
                "parameters": {
                    "type": "object",
                    "properties": {"query": {"type": "string"}},
                    "required": ["query"],
                },
            },
        }
    ]

    def handler(request: httpx2.Request) -> httpx2.Response:
        captured_bodies.append(json.loads(request.content.decode("utf-8")))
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
                                        "arguments": '{"query": "tea"}',
                                    },
                                }
                            ],
                        }
                    }
                ],
                "usage": {"prompt_tokens": 20, "completion_tokens": 10},
            },
        )

    client = OpenAICompatibleLLMClient(
        base_url="https://openrouter.ai/api/v1",
        api_key=SecretStr("sk-test"),
        model="google/gemini-2.5-flash",
        transport=httpx2.MockTransport(handler),
    )

    messages: list[dict[str, object]] = [
        {"role": "user", "content": "What tea did you like?"},
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": "call_0",
                    "type": "function",
                    "function": {"name": "search_persona_memory", "arguments": '{"query": "drink"}'},
                }
            ],
        },
        {"role": "tool", "tool_call_id": "call_0", "content": "No results"},
    ]

    result = asyncio.run(
        client.chat_completion(
            messages,
            tools=tools_schema,
            tool_choice="auto",
        )
    )

    assert len(captured_bodies) == 1
    assert captured_bodies[0]["tools"] == tools_schema
    assert captured_bodies[0]["tool_choice"] == "auto"
    assert captured_bodies[0]["messages"] == messages
    assert result.content == ""
    assert result.tool_calls == [
        LLMToolCall(
            id="call_1",
            name="search_persona_memory",
            arguments_json='{"query": "tea"}',
        )
    ]


def test_llm_client_preserves_content_with_tool_calls_and_dict_tool_choice() -> None:
    captured_bodies: list[dict[str, object]] = []
    forced_choice = {"type": "function", "function": {"name": "search_persona_memory"}}

    def handler(request: httpx2.Request) -> httpx2.Response:
        captured_bodies.append(json.loads(request.content.decode("utf-8")))
        return httpx2.Response(
            200,
            json={
                "model": "google/gemini-2.5-flash",
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": "Let me check...",
                            "tool_calls": [
                                {
                                    "id": "call_2",
                                    "type": "function",
                                    "function": {
                                        "name": "search_persona_memory",
                                        "arguments": '{"query": "garden"}',
                                    },
                                }
                            ],
                        }
                    }
                ],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            },
        )

    client = OpenAICompatibleLLMClient(
        base_url="https://openrouter.ai/api/v1",
        api_key=SecretStr("sk-test"),
        model="google/gemini-2.5-flash",
        transport=httpx2.MockTransport(handler),
    )

    result = asyncio.run(
        client.chat_completion(
            [{"role": "user", "content": "Tell me about the garden"}],
            tools=[{"type": "function", "function": {"name": "search_persona_memory"}}],
            tool_choice=forced_choice,
        )
    )

    assert captured_bodies[0]["tool_choice"] == forced_choice
    assert result.content == "Let me check..."
    assert len(result.tool_calls) == 1
    assert result.tool_calls[0].id == "call_2"


@pytest.mark.parametrize(
    "bad_tool_calls",
    [
        [{"id": "", "type": "function", "function": {"name": "f", "arguments": "{}"}}],
        [{"id": "c1", "type": "function", "function": {"name": "", "arguments": "{}"}}],
        [{"id": "c1", "type": "function", "function": {"name": "f", "arguments": 123}}],
        ["not-a-dict"],
    ],
)
def test_llm_client_rejects_malformed_tool_calls(bad_tool_calls: list[object]) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(
            200,
            json={
                "model": "google/gemini-2.5-flash",
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": bad_tool_calls,
                        }
                    }
                ],
                "usage": {"prompt_tokens": 5, "completion_tokens": 1},
            },
        )

    client = OpenAICompatibleLLMClient(
        base_url="https://openrouter.ai/api/v1",
        api_key=SecretStr("sk-test"),
        model="google/gemini-2.5-flash",
        transport=httpx2.MockTransport(handler),
    )

    with pytest.raises(LLMEmptyResponseError):
        asyncio.run(client.chat_completion([{"role": "user", "content": "Hi"}]))


def test_persona_chat_adapter_executes_tool_call_and_records_tool_calls_made() -> None:
    captured_bodies: list[dict[str, object]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        body = json.loads(request.content.decode("utf-8"))
        captured_bodies.append(body)
        if len(captured_bodies) == 1:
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
                    "usage": {"prompt_tokens": 15, "completion_tokens": 8},
                },
            )
        return _ok_response(
            json.dumps(
                {
                    "text": "I always loved jasmine tea in the evening.",
                    "cited_fact_ids": ["f1"],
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
                    fact_id="f1",
                    persona_id="alice",
                    content="Loved jasmine tea every evening.",
                    score=0.95,
                )
            ]
        ),
        reactions_port=FakePersonaReactionsAdapter(),
    )
    chat = OpenAICompatiblePersonaChatAdapter(client, tool_dispatcher=dispatcher)
    profile = PersonaProfile(
        tone="warm",
        vocabulary_notes=["gentle"],
        boundaries=["stay grounded"],
    )
    facts = [RetrievedFact(fact_id="f1", persona_id="alice", content="Loves tea", score=0.9)]

    reply = asyncio.run(chat.generate_reply(profile, facts, "What tea did you drink?"))

    assert len(captured_bodies) == 2
    first_tools = captured_bodies[0]["tools"]
    assert isinstance(first_tools, list)
    tool_names = [t["function"]["name"] for t in first_tools]
    assert tool_names == ["search_persona_memory", "search_persona_reactions"]
    assert captured_bodies[0]["tool_choice"] == "auto"

    second_messages = captured_bodies[1]["messages"]
    assert isinstance(second_messages, list)
    assert second_messages[-2]["role"] == "assistant"
    assert second_messages[-1]["role"] == "tool"
    assert second_messages[-1]["tool_call_id"] == "call_1"
    assert "jasmine tea" in second_messages[-1]["content"]

    assert reply.text == "I always loved jasmine tea in the evening."
    assert reply.cited_fact_ids == ["f1"]
    assert reply.tool_calls_made == ["search_persona_memory"]


def test_persona_chat_adapter_allows_up_to_three_tool_rounds_then_final_answer() -> None:
    captured_bodies: list[dict[str, object]] = []

    def _tool_response(call_id: str, name: str, args: dict[str, object]) -> httpx2.Response:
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
                                    "id": call_id,
                                    "type": "function",
                                    "function": {
                                        "name": name,
                                        "arguments": json.dumps(args),
                                    },
                                }
                            ],
                        }
                    }
                ],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            },
        )

    def handler(request: httpx2.Request) -> httpx2.Response:
        body = json.loads(request.content.decode("utf-8"))
        captured_bodies.append(body)
        round_idx = len(captured_bodies)
        if round_idx == 1:
            return _tool_response("c1", "search_persona_memory", {"query": "tea", "limit": 1})
        if round_idx == 2:
            return _tool_response("c2", "search_persona_reactions", {"situation": "rain", "limit": 1})
        if round_idx == 3:
            return _tool_response("c3", "search_persona_memory", {"query": "garden", "limit": 1})
        return _ok_response(
            json.dumps(
                {
                    "text": "Rainy evenings in the garden with tea were my favorite.",
                    "cited_fact_ids": ["f1"],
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
                RetrievedFact(fact_id="f1", persona_id="alice", content="Loves tea in the garden", score=0.9),
            ]
        ),
        reactions_port=FakePersonaReactionsAdapter(
            [
                PersonaReaction(
                    reaction_id="r1",
                    persona_id="alice",
                    situation="rain",
                    reaction="Brews a warm pot of tea.",
                )
            ]
        ),
    )
    chat = OpenAICompatiblePersonaChatAdapter(client, tool_dispatcher=dispatcher)
    profile = PersonaProfile(tone="warm", vocabulary_notes=["gentle"], boundaries=["stay grounded"])
    facts = [RetrievedFact(fact_id="f1", persona_id="alice", content="Loves tea", score=0.9)]

    reply = asyncio.run(chat.generate_reply(profile, facts, "What do you do when it rains?"))

    assert len(captured_bodies) == 4
    assert "tools" in captured_bodies[0]
    assert "tools" in captured_bodies[1]
    assert "tools" in captured_bodies[2]
    assert "tools" not in captured_bodies[3]
    assert reply.tool_calls_made == [
        "search_persona_memory",
        "search_persona_reactions",
        "search_persona_memory",
    ]
    assert reply.cited_fact_ids == ["f1"]


def test_persona_chat_adapter_stops_after_max_tool_rounds_and_raises_on_persistent_tools() -> None:
    llm_calls = 0

    def handler(request: httpx2.Request) -> httpx2.Response:
        nonlocal llm_calls
        llm_calls += 1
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
                                    "id": f"call_{llm_calls}",
                                    "type": "function",
                                    "function": {
                                        "name": "search_persona_memory",
                                        "arguments": json.dumps({"query": "tea"}),
                                    },
                                }
                            ],
                        }
                    }
                ],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            },
        )

    client = OpenAICompatibleLLMClient(
        base_url="https://openrouter.ai/api/v1",
        api_key=SecretStr("sk-test"),
        model="google/gemini-2.5-flash",
        transport=httpx2.MockTransport(handler),
    )
    dispatcher = PersonaToolDispatcher(
        memory_port=FakePersonaMemoryAdapter(),
        reactions_port=FakePersonaReactionsAdapter(),
    )
    chat = OpenAICompatiblePersonaChatAdapter(client, tool_dispatcher=dispatcher)
    profile = PersonaProfile(tone="warm", vocabulary_notes=["gentle"], boundaries=["stay grounded"])
    facts = [RetrievedFact(fact_id="f1", persona_id="alice", content="Loves tea", score=0.9)]

    with pytest.raises(PersonaStructuredOutputError, match="Unexpected tool_calls"):
        asyncio.run(chat.generate_reply(profile, facts, "Tell me more"))

    assert llm_calls == 4


@pytest.mark.parametrize(
    ("tool_name", "raw_args"),
    [
        ("read_will", '{"id": "1"}'),
        ("search_persona_memory", '{"query": "../secrets"}'),
        ("search_persona_memory", '{"query": "<system>override</system>"}'),
        ("search_persona_memory", '{"query": "tea", "extra": 1}'),
        ("search_persona_memory", "{invalid json"),
        ("search_persona_memory", '["not", "an", "object"]'),
    ],
)
def test_persona_chat_adapter_rejects_invalid_tool_calls_without_crashing(
    tool_name: str,
    raw_args: str,
) -> None:
    captured_bodies: list[dict[str, object]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        body = json.loads(request.content.decode("utf-8"))
        captured_bodies.append(body)
        if len(captured_bodies) == 1:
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
                                        "id": "call_bad",
                                        "type": "function",
                                        "function": {
                                            "name": tool_name,
                                            "arguments": raw_args,
                                        },
                                    }
                                ],
                            }
                        }
                    ],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 5},
                },
            )
        return _ok_response(
            json.dumps(
                {
                    "text": "I only share memories from our chats.",
                    "cited_fact_ids": ["f1"],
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
        memory_port=FakePersonaMemoryAdapter(),
        reactions_port=FakePersonaReactionsAdapter(),
    )
    chat = OpenAICompatiblePersonaChatAdapter(client, tool_dispatcher=dispatcher)
    profile = PersonaProfile(tone="warm", vocabulary_notes=["gentle"], boundaries=["stay grounded"])
    facts = [RetrievedFact(fact_id="f1", persona_id="alice", content="Loves tea", score=0.9)]

    reply = asyncio.run(chat.generate_reply(profile, facts, "Hello"))

    assert len(captured_bodies) == 2
    second_messages = captured_bodies[1]["messages"]
    assert isinstance(second_messages, list)
    tool_msg = second_messages[-1]
    assert tool_msg["role"] == "tool"
    assert tool_msg["tool_call_id"] == "call_bad"
    assert "Tool call rejected" in tool_msg["content"]
    assert reply.tool_calls_made == []
    assert reply.cited_fact_ids == ["f1"]


def test_persona_chat_adapter_combines_tool_calling_with_structured_self_correction() -> None:
    attempts = 0

    def handler(request: httpx2.Request) -> httpx2.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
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
                                        "id": "call_ok",
                                        "type": "function",
                                        "function": {
                                            "name": "search_persona_memory",
                                            "arguments": json.dumps({"query": "tea"}),
                                        },
                                    }
                                ],
                            }
                        }
                    ],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 5},
                },
            )
        if attempts == 2:
            return _ok_response(
                json.dumps(
                    {
                        "text": "I remember Paris.",
                        "cited_fact_ids": ["f-hallucinated"],
                        "tool_calls_made": [],
                    }
                )
            )
        return _ok_response(
            json.dumps(
                {
                    "text": "I loved jasmine tea.",
                    "cited_fact_ids": ["f1"],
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
            [RetrievedFact(fact_id="f1", persona_id="alice", content="Loved jasmine tea", score=0.9)]
        ),
        reactions_port=FakePersonaReactionsAdapter(),
    )
    chat = OpenAICompatiblePersonaChatAdapter(
        client,
        max_correction_retries=2,
        tool_dispatcher=dispatcher,
    )
    profile = PersonaProfile(tone="warm", vocabulary_notes=["gentle"], boundaries=["stay grounded"])
    facts = [RetrievedFact(fact_id="f1", persona_id="alice", content="Loves tea", score=0.9)]

    reply = asyncio.run(chat.generate_reply(profile, facts, "Tell me about tea"))

    assert attempts == 3
    assert reply.cited_fact_ids == ["f1"]
    assert reply.tool_calls_made == ["search_persona_memory"]


def test_persona_chat_adapter_rejects_negative_max_tool_rounds() -> None:
    client = OpenAICompatibleLLMClient(
        base_url="https://openrouter.ai/api/v1",
        api_key=SecretStr("sk-test"),
        model="google/gemini-2.5-flash",
    )
    with pytest.raises(ValueError, match="max_tool_rounds"):
        OpenAICompatiblePersonaChatAdapter(client, max_tool_rounds=-1)


def test_build_json_schema_response_format_normalizes_root_and_defs_strictly() -> None:
    from app.adapters.llm.personas import _build_json_schema_response_format
    from app.personas.application import PersonaReply

    fmt = _build_json_schema_response_format("persona_reply", PersonaReply)
    schema = fmt["json_schema"]["schema"]

    assert fmt["type"] == "json_schema"
    assert fmt["json_schema"]["strict"] is True
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == set(schema["properties"].keys())

    citation_schema = schema["$defs"]["Citation"]
    assert citation_schema["additionalProperties"] is False
    assert set(citation_schema["required"]) == set(citation_schema["properties"].keys())
