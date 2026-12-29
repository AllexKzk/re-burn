from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from app.adapters.caching import (
    BudgetConfig,
    BudgetExceededError,
    BudgetGuardLLMAdapter,
    CachingLLMAdapter,
    InMemoryTTLCache,
    SlidingWindowBudgetTracker,
    SqlAlchemyTTLCache,
    build_cache_friendly_messages,
)
from app.adapters.observability import InMemorySpanSink, InstrumentedLLMAdapter, Tracer
from app.cemetery.storage import create_database
from app.personas.application import LLMResponse
from app.personas.domain import AgentMessage, ToolSpec


class _CountingLLMPort:
    def __init__(self, response: LLMResponse | None = None, usage: dict[str, Any] | None = None) -> None:
        self._response = response or LLMResponse(content="ok", tokens_used=100)
        self.last_usage = usage
        self.calls = 0

    async def complete(
        self,
        messages: Sequence[AgentMessage],
        tools: Sequence[ToolSpec],
    ) -> LLMResponse:
        self.calls += 1
        return self._response


@pytest.mark.anyio
async def test_budget_guard_blocks_before_llm_call_on_token_and_cost_caps() -> None:
    inner = _CountingLLMPort()

    # 1. Input token cap
    guard_in = BudgetGuardLLMAdapter(
        inner,
        model_name="google/gemini-2.5-flash",
        config=BudgetConfig(max_input_tokens=5),
    )
    with pytest.raises(BudgetExceededError) as exc_in:
        await guard_in.complete([AgentMessage(role="user", content="x" * 100)], [])
    assert exc_in.value.reason == "max_input_tokens"
    assert inner.calls == 0

    # 2. Output token cap
    guard_out = BudgetGuardLLMAdapter(
        inner,
        model_name="google/gemini-2.5-flash",
        config=BudgetConfig(max_output_tokens=100),
        max_output_tokens_requested=200,
    )
    with pytest.raises(BudgetExceededError) as exc_out:
        await guard_out.complete([AgentMessage(role="user", content="hi")], [])
    assert exc_out.value.reason == "max_output_tokens"
    assert inner.calls == 0

    # 3. Per-request USD cap
    guard_req = BudgetGuardLLMAdapter(
        inner,
        model_name="openai/gpt-4o",
        config=BudgetConfig(max_request_cost_usd=0.0001, max_output_tokens=1000),
    )
    with pytest.raises(BudgetExceededError) as exc_req:
        await guard_req.complete([AgentMessage(role="user", content="hi")], [])
    assert exc_req.value.reason == "max_request_cost_usd"
    assert inner.calls == 0


@pytest.mark.anyio
async def test_sliding_window_session_budget_blocks_and_resets_after_window() -> None:
    now = 1000.0
    tracker = SlidingWindowBudgetTracker(window_seconds=60.0, clock_fn=lambda: now)
    inner = _CountingLLMPort(
        usage={"model": "openai/gpt-4o", "input_tokens": 1000, "output_tokens": 1000, "cost_usd": 0.015}
    )
    guard = BudgetGuardLLMAdapter(
        inner,
        model_name="openai/gpt-4o",
        config=BudgetConfig(
            max_request_cost_usd=0.05,
            max_output_tokens=500,
            max_session_cost_usd=0.02,
            window_seconds=60.0,
        ),
        tracker=tracker,
        scope_key="user-42",
    )

    await guard.complete([AgentMessage(role="user", content="first")], [])
    assert inner.calls == 1
    assert tracker.current_spend("user-42") == pytest.approx(0.015)

    with pytest.raises(BudgetExceededError) as exc:
        await guard.complete([AgentMessage(role="user", content="second")], [])
    assert exc.value.reason == "max_session_cost_usd"
    assert inner.calls == 1

    # Advance past 60s window -> spend expires
    now = 1061.0
    await guard.complete([AgentMessage(role="user", content="after window")], [])
    assert inner.calls == 2


@pytest.mark.anyio
async def test_exact_response_cache_hits_and_records_cache_hits_in_trace() -> None:
    now = 500.0
    backend = InMemoryTTLCache(clock_fn=lambda: now)
    inner = _CountingLLMPort(
        response=LLMResponse(content="Cached answer", tokens_used=120),
        usage={"model": "google/gemini-2.5-flash", "input_tokens": 80, "output_tokens": 40},
    )
    cached_llm = CachingLLMAdapter(
        inner,
        backend=backend,
        model_name="google/gemini-2.5-flash",
        prompt_version="v1",
        context_hash="ctx-abc",
        tenant_id="tenant-1",
        temperature=0.0,
        ttl_seconds=60.0,
        clock_fn=lambda: now,
    )
    sink = InMemorySpanSink()
    tracer = Tracer(sink=sink)
    inst_llm = InstrumentedLLMAdapter(cached_llm, tracer, model_name="google/gemini-2.5-flash")

    with tracer.start_root_span("rag.answer", session_id="s1"):
        r1 = await inst_llm.complete([AgentMessage(role="user", content="hello   world")], [])
        r2 = await inst_llm.complete([AgentMessage(role="user", content="hello world")], [])

    assert r1.content == "Cached answer"
    assert r2.content == "Cached answer"
    assert inner.calls == 1
    assert cached_llm.cache_hits == 1

    gen_spans = [s for s in sink.spans if s.name == "llm.generation"]
    assert gen_spans[0].attributes["cache_hit"] is False
    assert gen_spans[0].attributes["cache_hits"] == 0
    assert gen_spans[1].attributes["cache_hit"] is True
    assert gen_spans[1].attributes["cache_hits"] == 1
    assert gen_spans[1].attributes["cost_usd"] == 0.0

    # Different tenant_id -> cache miss
    other_tenant = CachingLLMAdapter(
        inner,
        backend=backend,
        model_name="google/gemini-2.5-flash",
        prompt_version="v1",
        context_hash="ctx-abc",
        tenant_id="tenant-2",
        temperature=0.0,
        ttl_seconds=60.0,
        clock_fn=lambda: now,
    )
    await other_tenant.complete([AgentMessage(role="user", content="hello world")], [])
    assert inner.calls == 2

    # TTL expiry -> cache miss
    now = 561.0
    await cached_llm.complete([AgentMessage(role="user", content="hello world")], [])
    assert inner.calls == 3


@pytest.mark.anyio
async def test_non_zero_temperature_bypasses_exact_cache_and_sqlalchemy_backend_persists(
    tmp_path: Path,
) -> None:
    inner = _CountingLLMPort(response=LLMResponse(content="creative", tokens_used=50))
    creative = CachingLLMAdapter(inner, temperature=0.7)
    await creative.complete([AgentMessage(role="user", content="hi")], [])
    await creative.complete([AgentMessage(role="user", content="hi")], [])
    assert inner.calls == 2
    assert creative.cache_hits == 0

    engine = create_database(f"sqlite:///{tmp_path / 'llm_cache.db'}")
    now = 100.0
    inner_sql = _CountingLLMPort(response=LLMResponse(content="from db", tokens_used=60))
    writer = CachingLLMAdapter(
        inner_sql,
        backend=SqlAlchemyTTLCache(engine, clock_fn=lambda: now),
        model_name="google/gemini-2.5-flash",
        temperature=0.0,
        ttl_seconds=120.0,
        clock_fn=lambda: now,
    )
    await writer.complete([AgentMessage(role="user", content="persisted?")], [])
    assert inner_sql.calls == 1

    reader = CachingLLMAdapter(
        inner_sql,
        backend=SqlAlchemyTTLCache(engine, clock_fn=lambda: now),
        model_name="google/gemini-2.5-flash",
        temperature=0.0,
        ttl_seconds=120.0,
        clock_fn=lambda: now,
    )
    r = await reader.complete([AgentMessage(role="user", content="persisted?")], [])
    assert r.content == "from db"
    assert inner_sql.calls == 1

    # TTL expiry removes stale row
    now = 221.0
    expired_reader = CachingLLMAdapter(
        inner_sql,
        backend=SqlAlchemyTTLCache(engine, clock_fn=lambda: now),
        model_name="google/gemini-2.5-flash",
        temperature=0.0,
        ttl_seconds=120.0,
        clock_fn=lambda: now,
    )
    await expired_reader.complete([AgentMessage(role="user", content="persisted?")], [])
    assert inner_sql.calls == 2


def test_prompt_caching_layout_keeps_static_system_prefix_first_and_identical() -> None:
    tools = [
        ToolSpec(name="z_tool", description="Last alphabetically", parameters={}),
        ToolSpec(name="a_tool", description="First alphabetically", parameters={}),
    ]
    msgs_1 = build_cache_friendly_messages(
        static_system_prompt="You are a memorial persona.",
        tools=tools,
        history=[{"role": "user", "content": "Hi"}],
        dynamic_context="<retrieved_fact>Fact A</retrieved_fact>",
        user_message="Question 1",
    )
    msgs_2 = build_cache_friendly_messages(
        static_system_prompt="You are a memorial persona.",
        tools=list(reversed(tools)),
        history=[
            {"role": "user", "content": "Hi"},
            {"role": "assistant", "content": "Hello"},
        ],
        dynamic_context="<retrieved_fact>Fact B</retrieved_fact>",
        user_message="Question 2",
    )

    assert msgs_1[0].role == "system"
    assert msgs_1[0].content == msgs_2[0].content
    assert msgs_1[0].content.index("a_tool") < msgs_1[0].content.index("z_tool")
    assert msgs_1[-1].role == "user"
    assert "Fact A" in msgs_1[-1].content
    assert "Question 1" in msgs_1[-1].content
