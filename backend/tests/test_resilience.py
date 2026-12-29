import asyncio
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.adapters.llm.client import LLMNonRetryableError, LLMTransientError
from app.adapters.observability import InMemorySpanSink, InstrumentedLLMAdapter, Tracer
from app.adapters.resilience import (
    AllLLMProvidersFailedError,
    CircuitBreaker,
    ResilientLLMAdapter,
    ResilientToolExecutorAdapter,
    build_degraded_rag_reply,
)
from app.main import create_app
from app.personas.application import LLMResponse
from app.personas.domain import AgentMessage, RetrievedFact, ToolResult, ToolSpec
from app.personas.router import get_persona_chat_port, get_persona_retriever


class _ScriptedLLMPort:
    def __init__(self, outcomes: list[LLMResponse | Exception], *, sleep_seconds: float = 0.0) -> None:
        self._outcomes = list(outcomes)
        self._sleep_seconds = sleep_seconds
        self.calls = 0

    async def complete(
        self,
        messages: Sequence[AgentMessage],
        tools: Sequence[ToolSpec],
    ) -> LLMResponse:
        self.calls += 1
        if self._sleep_seconds > 0:
            await asyncio.sleep(self._sleep_seconds)
        outcome = self._outcomes.pop(0) if self._outcomes else LLMResponse(content="ok", tokens_used=10)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class _SlowToolExecutor:
    def __init__(self, delay_seconds: float) -> None:
        self._delay_seconds = delay_seconds

    async def list_tools(self) -> list[ToolSpec]:
        await asyncio.sleep(self._delay_seconds)
        return []

    async def execute(self, tool_name: str, arguments: dict[str, Any]) -> ToolResult:
        await asyncio.sleep(self._delay_seconds)
        return ToolResult(tool_name=tool_name, output="ok", is_error=False)


@pytest.mark.anyio
async def test_exponential_backoff_with_jitter_retries_only_transient_errors() -> None:
    delays: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        delays.append(seconds)

    primary = _ScriptedLLMPort(
        [
            LLMTransientError("rate limited", status_code=429),
            LLMTransientError("bad gateway", status_code=502),
            LLMResponse(content="recovered", tokens_used=40),
        ]
    )
    adapter = ResilientLLMAdapter(
        primary,
        timeout_seconds=1.0,
        max_retries=2,
        backoff_base_seconds=0.5,
        jitter_ratio=0.5,
        sleep_fn=fake_sleep,
        rand_fn=lambda: 0.5,
    )

    resp = await adapter.complete([AgentMessage(role="user", content="hi")], [])
    assert resp.content == "recovered"
    assert primary.calls == 3
    # attempt 0: 0.5 * (1 + 0.5*0.5) = 0.625; attempt 1: 1.0 * (1 + 0.5*0.5) = 1.25
    assert delays == [pytest.approx(0.625), pytest.approx(1.25)]


@pytest.mark.anyio
@pytest.mark.parametrize(
    "exc",
    [
        LLMNonRetryableError("bad request", status_code=400),
        LLMNonRetryableError("unauthorized", status_code=401),
        LLMNonRetryableError("forbidden", status_code=403),
        PermissionError("missing role"),
        ValueError("invalid input"),
    ],
)
async def test_non_retryable_errors_fail_immediately_without_retries_or_fallback(exc: Exception) -> None:
    delays: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        delays.append(seconds)

    primary = _ScriptedLLMPort([exc])
    secondary = _ScriptedLLMPort([LLMResponse(content="should not run", tokens_used=10)])
    breaker = CircuitBreaker(failure_threshold=1, cooldown_seconds=30.0)
    adapter = ResilientLLMAdapter(
        primary,
        secondary=secondary,
        circuit_breaker=breaker,
        max_retries=2,
        sleep_fn=fake_sleep,
    )

    with pytest.raises(type(exc)):
        await adapter.complete([AgentMessage(role="user", content="hi")], [])

    assert primary.calls == 1
    assert secondary.calls == 0
    assert delays == []
    closed_state: str = breaker.state
    assert closed_state == "CLOSED"


@pytest.mark.anyio
async def test_hard_timeout_triggers_fallback_and_tool_timeout_returns_error_result() -> None:
    primary = _ScriptedLLMPort([], sleep_seconds=0.2)
    secondary = _ScriptedLLMPort([LLMResponse(content="from secondary", tokens_used=25)])
    sink = InMemorySpanSink()
    tracer = Tracer(sink=sink)

    resilient_llm = ResilientLLMAdapter(
        primary,
        secondary=secondary,
        primary_model="google/gemini-2.5-flash",
        secondary_model="openai/gpt-4o-mini",
        timeout_seconds=0.02,
        max_retries=0,
    )
    inst_llm = InstrumentedLLMAdapter(resilient_llm, tracer, model_name="google/gemini-2.5-flash")

    with tracer.start_root_span("agent.run", session_id="s1"):
        resp = await inst_llm.complete([AgentMessage(role="user", content="hi")], [])

    assert resp.content == "from secondary"
    gen_span = next(s for s in sink.spans if s.name == "llm.generation")
    assert gen_span.attributes["model"] == "openai/gpt-4o-mini"
    assert gen_span.attributes["fallback_used"] is True

    resilient_tool = ResilientToolExecutorAdapter(_SlowToolExecutor(0.2), timeout_seconds=0.02)
    tool_res = await resilient_tool.execute("mcp_slow", {})
    assert tool_res.is_error is True
    assert "timed out" in tool_res.output


@pytest.mark.anyio
async def test_circuit_breaker_open_bypasses_primary_and_recovers_via_half_open() -> None:
    now = 100.0

    def clock() -> float:
        return now

    breaker = CircuitBreaker(failure_threshold=2, cooldown_seconds=10.0, clock_fn=clock)
    primary = _ScriptedLLMPort(
        [
            LLMTransientError("503", status_code=503),
            LLMTransientError("503", status_code=503),
            LLMResponse(content="primary recovered", tokens_used=30),
        ]
    )
    secondary = _ScriptedLLMPort(
        [
            LLMResponse(content="fallback-1", tokens_used=15),
            LLMResponse(content="fallback-2", tokens_used=15),
            LLMResponse(content="fallback-3", tokens_used=15),
        ]
    )
    adapter = ResilientLLMAdapter(
        primary,
        secondary=secondary,
        circuit_breaker=breaker,
        max_retries=0,
    )

    r1 = await adapter.complete([AgentMessage(role="user", content="1")], [])
    r2 = await adapter.complete([AgentMessage(role="user", content="2")], [])
    assert r1.content == "fallback-1"
    assert r2.content == "fallback-2"
    assert breaker.state == "OPEN"
    assert primary.calls == 2

    # In OPEN state, primary must NOT be called at all
    r3 = await adapter.complete([AgentMessage(role="user", content="3")], [])
    assert r3.content == "fallback-3"
    assert primary.calls == 2

    # Advance clock past cooldown -> HALF_OPEN -> probe succeeds -> CLOSED
    now = 111.0
    half_open_state: str = breaker.state
    assert half_open_state == "HALF_OPEN"
    r4 = await adapter.complete([AgentMessage(role="user", content="4")], [])
    assert r4.content == "primary recovered"
    assert primary.calls == 3
    closed_state: str = breaker.state
    assert closed_state == "CLOSED"


@pytest.mark.anyio
async def test_graceful_degradation_when_all_providers_fail() -> None:
    primary = _ScriptedLLMPort([LLMTransientError("504", status_code=504)])
    secondary = _ScriptedLLMPort([TimeoutError("secondary timeout")])

    degrading = ResilientLLMAdapter(
        primary,
        secondary=secondary,
        max_retries=0,
        graceful_degradation=True,
    )
    resp = await degrading.complete([AgentMessage(role="user", content="hi")], [])
    assert "[degraded]" in resp.content
    assert degrading.last_usage is not None
    assert degrading.last_usage["finish_reason"] == "degraded"
    assert degrading.last_usage["fallback_used"] is True

    strict = ResilientLLMAdapter(
        _ScriptedLLMPort([LLMTransientError("504", status_code=504)]),
        secondary=_ScriptedLLMPort([LLMTransientError("503", status_code=503)]),
        max_retries=0,
        graceful_degradation=False,
    )
    with pytest.raises(AllLLMProvidersFailedError):
        await strict.complete([AgentMessage(role="user", content="hi")], [])


def test_build_degraded_rag_reply_and_stream_endpoint_degradation(tmp_path: Path) -> None:
    facts = [
        RetrievedFact(
            fact_id="fact-1",
            persona_id="demo-1",
            content="He played saxophone in Kazan.",
            visibility="public",
            score=0.9,
        )
    ]
    degraded = build_degraded_rag_reply(facts)
    assert "[degraded]" in degraded.text
    assert "He played saxophone in Kazan." in degraded.text
    assert degraded.cited_fact_ids == ["fact-1"]

    class _TransientFailingChatPort:
        async def generate_reply(self, profile: Any, facts_arg: Any, user_message: str) -> Any:
            raise LLMTransientError("OpenRouter 503", status_code=503)

    class _StubRetriever:
        async def append_chat_message(self, *args: Any, **kwargs: Any) -> None:
            return None

    app = create_app(f"sqlite:///{tmp_path / 'resilience.db'}")
    app.dependency_overrides[get_persona_chat_port] = lambda: _TransientFailingChatPort()
    app.dependency_overrides[get_persona_retriever] = lambda: _StubRetriever()
    client = TestClient(app)

    resp = client.post(
        "/personas/demo-1/chat/stream",
        json={"user_message": "Tell me about his music", "allowed_visibilities": ["public"]},
    )
    assert resp.status_code == 200
    events = [
        json.loads(line[6:])
        for line in resp.text.splitlines()
        if line.startswith("data: ")
    ]
    done = events[-1]
    assert done["type"] == "done"
    assert done["status"] == "degraded"
    assert "[degraded]" in done["reply"]["text"]
