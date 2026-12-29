import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.adapters.observability import (
    CompositeSpanSink,
    InMemorySpanSink,
    InstrumentedAgentRunner,
    InstrumentedLLMAdapter,
    InstrumentedRetrieverAdapter,
    InstrumentedToolExecutorAdapter,
    JsonlSpanSink,
    LangfuseSpanSink,
    SpanRecord,
    Tracer,
    estimate_llm_cost_usd,
)
from app.core.config import load_settings
from app.main import create_app
from app.personas.application import AgentRunner, LLMResponse
from app.personas.domain import (
    AgentMessage,
    HybridSearchQuery,
    IndexedFactDocument,
    RetrievedFact,
    ToolCallRequest,
    ToolResult,
    ToolSpec,
    VisibilityCircle,
)
from app.personas.infrastructure import FakePersonaChatAdapter
from app.personas.router import get_persona_chat_port, get_persona_retriever, get_tracer


class _FakeLLMPort:
    def __init__(self, responses: list[LLMResponse], usage: dict[str, Any] | None = None) -> None:
        self._responses = list(responses)
        self.last_usage: dict[str, Any] | None = usage

    async def complete(
        self,
        messages: Sequence[AgentMessage],
        tools: Sequence[ToolSpec],
    ) -> LLMResponse:
        return self._responses.pop(0)


class _FakeToolExecutor:
    async def list_tools(self) -> list[ToolSpec]:
        return [
            ToolSpec(
                name="search_persona_memory",
                description="Search memory",
                parameters={"type": "object", "properties": {"query": {"type": "string"}}},
                read_only=True,
                is_destructive=False,
            )
        ]

    async def execute(self, tool_name: str, arguments: dict[str, Any]) -> ToolResult:
        return ToolResult(tool_name=tool_name, output="Found fact", is_error=False)


class _FakeRetriever:
    async def get_indexed_hashes(
        self,
        persona_id: str,
        visibility: VisibilityCircle | None = None,
    ) -> dict[str, str]:
        return {}

    async def index_facts(self, facts: list[IndexedFactDocument]) -> None:
        return None

    async def delete_stale_facts(
        self,
        persona_id: str,
        active_fact_ids: Sequence[str],
        visibility: VisibilityCircle | None = None,
    ) -> int:
        return 0

    async def search_hybrid(
        self,
        query: HybridSearchQuery,
        query_embedding: Sequence[float],
    ) -> list[RetrievedFact]:
        return [
            RetrievedFact(
                fact_id="fact-1",
                persona_id=query.persona_id,
                content="He loved jazz.",
                visibility="public",
                score=0.95,
            )
        ]


class _BrokenSpanSink:
    def emit(self, span: SpanRecord) -> None:
        raise RuntimeError("OTel collector unreachable")


def test_estimate_llm_cost_usd_accounts_for_cached_tokens_and_unknown_models() -> None:
    cost = estimate_llm_cost_usd(
        "google/gemini-2.5-flash",
        input_tokens=1_000_000,
        output_tokens=500_000,
        cached_tokens=400_000,
    )
    # (600k * 0.15 + 400k * 0.0375 + 500k * 0.60) / 1M = 0.09 + 0.015 + 0.30 = 0.405
    assert cost == pytest.approx(0.405)
    assert estimate_llm_cost_usd("local-fake-model", input_tokens=100, output_tokens=50) == 0.0


@pytest.mark.anyio
async def test_instrumented_agent_runner_emits_root_and_child_spans_with_cost() -> None:
    sink = InMemorySpanSink()
    tracer = Tracer(sink=sink, app_version="1.2.3", trace_content_enabled=False)

    llm = _FakeLLMPort(
        responses=[
            LLMResponse(
                content="",
                tool_calls=(
                    ToolCallRequest(
                        call_id="call-1",
                        tool_name="search_persona_memory",
                        arguments={"query": "music"},
                    ),
                ),
                tokens_used=1200,
            ),
            LLMResponse(content="He loved jazz.", tokens_used=800),
        ],
        usage={
            "model": "google/gemini-2.5-flash",
            "input_tokens": 1000,
            "output_tokens": 200,
            "cached_tokens": 200,
            "fallback_used": False,
        },
    )
    inst_llm = InstrumentedLLMAdapter(llm, tracer, model_name="google/gemini-2.5-flash")
    inst_tools = InstrumentedToolExecutorAdapter(_FakeToolExecutor(), tracer)
    runner = AgentRunner(inst_llm, inst_tools)
    inst_runner = InstrumentedAgentRunner(runner, tracer)

    result = await inst_runner.run(
        "What music did he like?",
        session_id="sess-42",
        tenant_id="tenant-7",
    )
    assert result.stop_reason == "completed"
    assert result.final_answer == "He loved jazz."

    by_name = {s.name: s for s in sink.spans}
    assert "agent.run" in by_name
    assert "tool.call" in by_name
    llm_spans = [s for s in sink.spans if s.name == "llm.generation"]
    assert len(llm_spans) == 2

    root = by_name["agent.run"]
    assert root.parent_span_id is None
    assert root.attributes["trace_id"] == root.trace_id
    assert root.attributes["session_id"] == "sess-42"
    assert root.attributes["tenant_id"] == "tenant-7"
    assert root.attributes["app_version"] == "1.2.3"
    assert root.attributes["status"] == "ok"
    assert root.attributes["total_latency_ms"] >= 0.0

    expected_total_cost = sum(s.attributes["cost_usd"] for s in llm_spans)
    assert root.attributes["total_cost_usd"] == pytest.approx(expected_total_cost)
    assert expected_total_cost > 0.0

    for child in [*llm_spans, by_name["tool.call"]]:
        assert child.trace_id == root.trace_id
        assert child.parent_span_id == root.span_id

    first_llm = llm_spans[0]
    assert first_llm.attributes["model"] == "google/gemini-2.5-flash"
    assert first_llm.attributes["input_tokens"] == 1000
    assert first_llm.attributes["output_tokens"] == 200
    assert first_llm.attributes["cached_tokens"] == 200
    assert first_llm.attributes["finish_reason"] == "tool_calls"
    assert first_llm.attributes["fallback_used"] is False

    tool_span = by_name["tool.call"]
    assert tool_span.attributes["tool_name"] == "search_persona_memory"
    assert tool_span.attributes["status"] == "ok"
    assert tool_span.attributes["latency_ms"] >= 0.0


@pytest.mark.anyio
async def test_instrumented_retriever_emits_hybrid_span() -> None:
    sink = InMemorySpanSink()
    tracer = Tracer(sink=sink, trace_content_enabled=False)
    retriever = InstrumentedRetrieverAdapter(_FakeRetriever(), tracer)

    with tracer.start_root_span("rag.answer", session_id="p1", tenant_id="u1") as root:
        facts = await retriever.search_hybrid(
            HybridSearchQuery(persona_id="p1", query_text="jazz", limit=5),
            [0.1, 0.2, 0.3],
        )

    assert len(facts) == 1
    retrieval_spans = [s for s in sink.spans if s.name == "retrieval.hybrid"]
    assert len(retrieval_spans) == 1
    span = retrieval_spans[0]
    assert span.trace_id == root.trace_id
    assert span.parent_span_id == root.span_id
    assert span.attributes["top_k"] == 5
    assert span.attributes["hits"] == 1
    assert span.attributes["latency_ms"] >= 0.0
    assert "query_preview" not in span.attributes


@pytest.mark.anyio
async def test_fail_safe_telemetry_does_not_crash_on_broken_sink() -> None:
    tracer = Tracer(sink=_BrokenSpanSink())
    inst_llm = InstrumentedLLMAdapter(
        _FakeLLMPort([LLMResponse(content="Safe answer", tokens_used=10)]),
        tracer,
        model_name="google/gemini-2.5-flash",
    )
    inst_tools = InstrumentedToolExecutorAdapter(_FakeToolExecutor(), tracer)
    inst_retriever = InstrumentedRetrieverAdapter(_FakeRetriever(), tracer)
    inst_runner = InstrumentedAgentRunner(AgentRunner(inst_llm, inst_tools), tracer)

    result = await inst_runner.run("Hello", session_id="s1")
    facts = await inst_retriever.search_hybrid(
        HybridSearchQuery(persona_id="p1", query_text="hello", limit=3),
        [1.0, 0.0],
    )
    assert result.final_answer == "Safe answer"
    assert len(facts) == 1


@pytest.mark.anyio
async def test_privacy_by_design_trace_content_flag_and_sanitizer() -> None:
    sink_off = InMemorySpanSink()
    tracer_off = Tracer(sink=sink_off, trace_content_enabled=False)
    llm_off = InstrumentedLLMAdapter(
        _FakeLLMPort([LLMResponse(content="secret reply", tokens_used=10)]),
        tracer_off,
    )
    await llm_off.complete([AgentMessage(role="user", content="my email is a@b.com")], [])
    assert "prompt_preview" not in sink_off.spans[0].attributes
    assert "response_preview" not in sink_off.spans[0].attributes

    sink_on = InMemorySpanSink()
    tracer_on = Tracer(
        sink=sink_on,
        trace_content_enabled=True,
        content_sanitizer=lambda text: text.replace("a@b.com", "[EMAIL]"),
    )
    llm_on = InstrumentedLLMAdapter(
        _FakeLLMPort([LLMResponse(content="noted a@b.com", tokens_used=10)]),
        tracer_on,
    )
    await llm_on.complete([AgentMessage(role="user", content="my email is a@b.com")], [])
    attrs = sink_on.spans[0].attributes
    assert attrs["prompt_preview"] == "my email is [EMAIL]"
    assert attrs["response_preview"] == "noted [EMAIL]"


def test_jsonl_span_sink_writes_valid_jsonl_and_settings_load(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    trace_file = tmp_path / "traces.jsonl"
    monkeypatch.setenv("TRACE_CONTENT_ENABLED", "true")
    monkeypatch.setenv("TRACE_FILE_PATH", str(trace_file))
    monkeypatch.setenv("APP_VERSION", "2.0.0")
    settings = load_settings()
    assert settings.trace_content_enabled is True
    assert settings.trace_file_path == str(trace_file)
    assert settings.app_version == "2.0.0"

    tracer = Tracer(sink=JsonlSpanSink(trace_file), app_version=settings.app_version)
    with (
        tracer.start_root_span("rag.answer", session_id="p1", tenant_id="u1"),
        tracer.start_child_span("retrieval.hybrid", attributes={"top_k": 5, "hits": 2}),
    ):
        pass

    lines = trace_file.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2
    parsed = [json.loads(line) for line in lines]
    assert parsed[0]["name"] == "retrieval.hybrid"
    assert parsed[1]["name"] == "rag.answer"
    assert parsed[0]["trace_id"] == parsed[1]["trace_id"]


def test_stream_persona_chat_emits_rag_answer_and_llm_generation_spans(tmp_path: Path) -> None:
    app = create_app(f"sqlite:///{tmp_path / 'obs.db'}")
    sink = InMemorySpanSink()
    tracer = Tracer(sink=sink, app_version="0.9.0", trace_content_enabled=False)

    class _StubRetriever:
        async def append_chat_message(self, *args: Any, **kwargs: Any) -> None:
            return None

    app.dependency_overrides[get_persona_chat_port] = lambda: FakePersonaChatAdapter()
    app.dependency_overrides[get_persona_retriever] = lambda: _StubRetriever()
    app.dependency_overrides[get_tracer] = lambda: tracer

    client = TestClient(app)
    resp = client.post(
        "/personas/demo-1/chat/stream",
        json={"user_message": "Tell me about him", "allowed_visibilities": ["public"]},
    )
    assert resp.status_code == 200

    names = [s.name for s in sink.spans]
    assert "rag.answer" in names
    assert "llm.generation" in names
    root = next(s for s in sink.spans if s.name == "rag.answer")
    child = next(s for s in sink.spans if s.name == "llm.generation")
    assert child.trace_id == root.trace_id
    assert child.parent_span_id == root.span_id
    assert root.attributes["session_id"] == "demo-1"
    assert root.attributes["app_version"] == "0.9.0"


def test_langfuse_span_sink_forwards_root_and_generation_spans_fail_safe() -> None:
    recorded_calls: list[dict[str, Any]] = []
    ended_at: list[int | None] = []
    trace_updates: list[dict[str, Any]] = []

    class _FakeObservation:
        def update_trace(self, **kwargs: Any) -> None:
            trace_updates.append(kwargs)

        def end(self, *, end_time: int | None = None) -> None:
            ended_at.append(end_time)

    class _FakeLangfuseClient:
        def start_observation(self, **kwargs: Any) -> _FakeObservation:
            recorded_calls.append(kwargs)
            return _FakeObservation()

    sink = LangfuseSpanSink(client=_FakeLangfuseClient())
    tracer = Tracer(sink=CompositeSpanSink([_BrokenSpanSink(), sink]), app_version="1.0.0")

    with (
        tracer.start_root_span("rag.answer", session_id="persona-9", tenant_id="user-3"),
        tracer.start_child_span(
            "llm.generation",
            attributes={
                "model": "google/gemini-2.5-flash",
                "input_tokens": 120,
                "output_tokens": 30,
                "cached_tokens": 20,
                "cost_usd": 0.0001,
            },
        ),
    ):
        pass

    assert len(recorded_calls) == 2
    gen_call = recorded_calls[0]
    root_call = recorded_calls[1]
    assert gen_call["name"] == "llm.generation"
    assert gen_call["as_type"] == "generation"
    assert gen_call["model"] == "google/gemini-2.5-flash"
    assert gen_call["usage_details"] == {
        "input": 120,
        "output": 30,
        "cache_read_input_tokens": 20,
    }
    assert gen_call["cost_details"] == {"total": 0.0001}

    assert root_call["name"] == "rag.answer"
    assert root_call["as_type"] == "chain"
    assert trace_updates == [{"session_id": "persona-9", "user_id": "user-3"}]
    assert len(ended_at) == 2

    class _FailingLangfuseClient:
        def start_observation(self, **kwargs: Any) -> Any:
            raise RuntimeError("Langfuse unreachable")

    broken_lf = LangfuseSpanSink(client=_FailingLangfuseClient())
    Tracer(sink=broken_lf).start_root_span("agent.run").__enter__()

