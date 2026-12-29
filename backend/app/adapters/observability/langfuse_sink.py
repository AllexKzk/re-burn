import logging
from collections.abc import Sequence
from typing import Any, Literal

from langfuse import Langfuse
from langfuse.types import TraceContext

from app.adapters.observability.tracer import SpanRecord, SpanSink

logger = logging.getLogger(__name__)

_ObservationType = Literal[
    "generation",
    "embedding",
    "span",
    "agent",
    "tool",
    "chain",
    "retriever",
    "evaluator",
    "guardrail",
]


def _resolve_observation_type(span_name: str) -> _ObservationType:
    if span_name == "llm.generation":
        return "generation"
    if span_name == "retrieval.hybrid":
        return "retriever"
    if span_name == "tool.call":
        return "tool"
    if span_name == "agent.run":
        return "agent"
    if span_name == "rag.answer":
        return "chain"
    return "span"


class CompositeSpanSink:
    """Fan-out SpanSink that forwards spans to multiple sinks independently."""

    def __init__(self, sinks: Sequence[SpanSink]) -> None:
        self._sinks = list(sinks)

    def emit(self, span: SpanRecord) -> None:
        for sink in self._sinks:
            try:
                sink.emit(span)
            except Exception:
                logger.debug("CompositeSpanSink child emit failed", exc_info=True)


class LangfuseSpanSink:
    """Fail-safe SpanSink forwarding spans to Langfuse via the official Langfuse SDK."""

    def __init__(
        self,
        *,
        public_key: str | None = None,
        secret_key: str | None = None,
        host: str = "https://cloud.langfuse.com",
        client: Any | None = None,
    ) -> None:
        self._client: Any | None = client
        if self._client is None and public_key and secret_key:
            try:
                self._client = Langfuse(
                    public_key=public_key,
                    secret_key=secret_key,
                    host=host,
                )
            except Exception:
                logger.debug("Failed to initialize Langfuse client", exc_info=True)
                self._client = None

    def emit(self, span: SpanRecord) -> None:
        if self._client is None:
            return
        try:
            trace_context = (
                TraceContext(trace_id=span.trace_id, parent_span_id=span.parent_span_id)
                if span.parent_span_id is not None
                else TraceContext(trace_id=span.trace_id)
            )
            obs_type = _resolve_observation_type(span.name)
            level: Literal["DEFAULT", "ERROR"] = "ERROR" if span.status == "error" else "DEFAULT"

            kwargs: dict[str, Any] = {
                "trace_context": trace_context,
                "name": span.name,
                "as_type": obs_type,
                "metadata": dict(span.attributes),
                "level": level,
            }
            if obs_type == "generation":
                model = span.attributes.get("model")
                if isinstance(model, str) and model:
                    kwargs["model"] = model
                input_tokens = span.attributes.get("input_tokens")
                output_tokens = span.attributes.get("output_tokens")
                cached_tokens = span.attributes.get("cached_tokens")
                usage_details: dict[str, int] = {}
                if isinstance(input_tokens, int):
                    usage_details["input"] = input_tokens
                if isinstance(output_tokens, int):
                    usage_details["output"] = output_tokens
                if isinstance(cached_tokens, int) and cached_tokens > 0:
                    usage_details["cache_read_input_tokens"] = cached_tokens
                if usage_details:
                    kwargs["usage_details"] = usage_details
                cost_usd = span.attributes.get("cost_usd")
                if isinstance(cost_usd, (int, float)):
                    kwargs["cost_details"] = {"total": float(cost_usd)}

            observation = self._client.start_observation(**kwargs)
            if span.parent_span_id is None and hasattr(observation, "update_trace"):
                session_id = span.attributes.get("session_id")
                tenant_id = span.attributes.get("tenant_id")
                if session_id is not None or tenant_id is not None:
                    observation.update_trace(
                        session_id=str(session_id) if session_id is not None else None,
                        user_id=str(tenant_id) if tenant_id is not None else None,
                    )
            observation.end(end_time=span.end_time_ns)
            if span.parent_span_id is None and hasattr(self._client, "flush"):
                self._client.flush()
        except Exception:
            logger.debug("LangfuseSpanSink emit failed for span %s", span.name, exc_info=True)
