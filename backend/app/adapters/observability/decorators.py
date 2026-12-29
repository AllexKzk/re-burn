from collections.abc import Sequence
from typing import Any

from app.adapters.observability.pricing import estimate_llm_cost_usd
from app.adapters.observability.tracer import Tracer
from app.personas.application import (
    AgentRunner,
    LLMPort,
    LLMResponse,
    RetrieverPort,
    ToolExecutorPort,
)
from app.personas.domain import (
    AgentMessage,
    AgentResult,
    AgentState,
    HybridSearchQuery,
    IndexedFactDocument,
    RetrievedFact,
    ToolResult,
    ToolSpec,
    VisibilityCircle,
)


def _estimate_token_split(
    messages: Sequence[AgentMessage],
    response: LLMResponse,
) -> tuple[int, int]:
    """Derive (input_tokens, output_tokens) when the inner LLMPort only reports tokens_used."""
    total = response.tokens_used
    if total <= 0:
        return 0, 0
    prompt_chars = sum(len(msg.content) for msg in messages)
    reply_chars = len(response.content) + sum(len(str(tc.arguments)) for tc in response.tool_calls)
    total_chars = prompt_chars + reply_chars
    if total_chars <= 0:
        return total, 0
    input_tokens = round(total * (prompt_chars / total_chars))
    output_tokens = max(0, total - input_tokens)
    return input_tokens, output_tokens


class InstrumentedLLMAdapter:
    """LLMPort decorator recording `llm.generation` spans, tokens, and USD cost."""

    def __init__(
        self,
        inner: LLMPort,
        tracer: Tracer,
        *,
        model_name: str = "unknown",
    ) -> None:
        self._inner = inner
        self._tracer = tracer
        self._model_name = model_name

    async def complete(
        self,
        messages: Sequence[AgentMessage],
        tools: Sequence[ToolSpec],
    ) -> LLMResponse:
        with self._tracer.start_child_span("llm.generation") as span:
            span.set_attribute("model", self._model_name)
            span.set_attribute("fallback_used", False)
            if self._tracer.trace_content_enabled and messages:
                last_msg = messages[-1].content
                sanitized_prompt = self._tracer.sanitize_text(last_msg[:500])
                if sanitized_prompt is not None:
                    span.set_attribute("prompt_preview", sanitized_prompt)

            try:
                response = await self._inner.complete(messages, tools)
            except Exception:
                span.set_attribute("finish_reason", "error")
                raise

            usage = getattr(self._inner, "last_usage", None)
            if isinstance(usage, dict):
                resolved_model = str(usage.get("model") or self._model_name)
                input_tokens = int(usage.get("input_tokens") or 0)
                output_tokens = int(usage.get("output_tokens") or 0)
                cached_tokens = int(usage.get("cached_tokens") or 0)
                fallback_used = bool(usage.get("fallback_used", False))
                finish_reason = str(
                    usage.get("finish_reason")
                    or ("tool_calls" if response.tool_calls else "stop")
                )
                explicit_cost = usage.get("cost_usd")
                cache_hit = usage.get("cache_hit")
                cache_hits = usage.get("cache_hits")
            else:
                resolved_model = self._model_name
                input_tokens, output_tokens = _estimate_token_split(messages, response)
                cached_tokens = 0
                fallback_used = False
                finish_reason = "tool_calls" if response.tool_calls else "stop"
                explicit_cost = None
                cache_hit = None
                cache_hits = None

            cost_usd = (
                float(explicit_cost)
                if isinstance(explicit_cost, (int, float))
                else estimate_llm_cost_usd(
                    resolved_model,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    cached_tokens=cached_tokens,
                )
            )

            span.set_attribute("model", resolved_model)
            span.set_attribute("input_tokens", input_tokens)
            span.set_attribute("output_tokens", output_tokens)
            span.set_attribute("cached_tokens", cached_tokens)
            span.set_attribute("cost_usd", cost_usd)
            span.set_attribute("finish_reason", finish_reason)
            span.set_attribute("fallback_used", fallback_used)
            if isinstance(cache_hit, bool):
                span.set_attribute("cache_hit", cache_hit)
            if isinstance(cache_hits, int):
                span.set_attribute("cache_hits", cache_hits)

            if self._tracer.trace_content_enabled and response.content:
                sanitized_reply = self._tracer.sanitize_text(response.content[:500])
                if sanitized_reply is not None:
                    span.set_attribute("response_preview", sanitized_reply)

            return response


class InstrumentedRetrieverAdapter:
    """RetrieverPort decorator recording `retrieval.hybrid` spans with top_k, hits, and latency."""

    def __init__(self, inner: RetrieverPort, tracer: Tracer) -> None:
        self._inner = inner
        self._tracer = tracer

    async def get_indexed_hashes(
        self,
        persona_id: str,
        visibility: VisibilityCircle | None = None,
    ) -> dict[str, str]:
        return await self._inner.get_indexed_hashes(persona_id, visibility)

    async def index_facts(self, facts: list[IndexedFactDocument]) -> None:
        await self._inner.index_facts(facts)

    async def delete_stale_facts(
        self,
        persona_id: str,
        active_fact_ids: Sequence[str],
        visibility: VisibilityCircle | None = None,
    ) -> int:
        return await self._inner.delete_stale_facts(persona_id, active_fact_ids, visibility)

    async def search_hybrid(
        self,
        query: HybridSearchQuery,
        query_embedding: Sequence[float],
    ) -> list[RetrievedFact]:
        with self._tracer.start_child_span(
            "retrieval.hybrid",
            attributes={"top_k": query.limit, "hits": 0},
        ) as span:
            if self._tracer.trace_content_enabled:
                sanitized_query = self._tracer.sanitize_text(query.query_text[:500])
                if sanitized_query is not None:
                    span.set_attribute("query_preview", sanitized_query)
            results = await self._inner.search_hybrid(query, query_embedding)
            span.set_attribute("hits", len(results))
            return results

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


class InstrumentedToolExecutorAdapter:
    """ToolExecutorPort decorator recording `tool.call` spans with tool_name, status, and latency."""

    def __init__(self, inner: ToolExecutorPort, tracer: Tracer) -> None:
        self._inner = inner
        self._tracer = tracer

    async def list_tools(self) -> list[ToolSpec]:
        return await self._inner.list_tools()

    async def execute(self, tool_name: str, arguments: dict[str, Any]) -> ToolResult:
        with self._tracer.start_child_span(
            "tool.call",
            attributes={"tool_name": tool_name},
        ) as span:
            result = await self._inner.execute(tool_name, arguments)
            if result.is_error:
                span.set_status("error")
            return result


class InstrumentedAgentRunner:
    """Wrapper around AgentRunner emitting a root `agent.run` span for the full trajectory."""

    def __init__(
        self,
        runner: AgentRunner,
        tracer: Tracer,
        *,
        app_version: str | None = None,
    ) -> None:
        self._runner = runner
        self._tracer = tracer
        self._app_version = app_version

    async def run(
        self,
        goal: str,
        *,
        session_id: str | None = None,
        tenant_id: str | None = None,
        initial_state: AgentState | None = None,
        approved_call_id: str | None = None,
    ) -> AgentResult:
        with self._tracer.start_root_span(
            "agent.run",
            session_id=session_id,
            tenant_id=tenant_id,
            app_version=self._app_version,
        ) as span:
            if self._tracer.trace_content_enabled:
                sanitized_goal = self._tracer.sanitize_text(goal[:500])
                if sanitized_goal is not None:
                    span.set_attribute("goal_preview", sanitized_goal)
            result = await self._runner.run(
                goal,
                initial_state=initial_state,
                approved_call_id=approved_call_id,
            )
            span.set_attribute("stop_reason", result.stop_reason)
            span.set_attribute("step_count", result.step_count)
            span.set_attribute("total_tokens", result.total_tokens)
            return result
