import contextvars
import logging
import threading
import time
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

logger = logging.getLogger(__name__)

SpanStatus = Literal["ok", "error"]


class SpanRecord(BaseModel):
    """Structured OpenTelemetry-compatible span record for JSONL / collector export."""

    model_config = ConfigDict(frozen=True)

    trace_id: str
    span_id: str
    parent_span_id: str | None = None
    name: str
    start_time_ns: int
    end_time_ns: int
    duration_ms: float = Field(ge=0.0)
    status: SpanStatus = "ok"
    attributes: dict[str, Any] = Field(default_factory=dict)


class SpanSink(Protocol):
    """Destination for completed spans (e.g. JSONL file, OTel exporter, in-memory)."""

    def emit(self, span: SpanRecord) -> None: ...


class NullSpanSink:
    """No-op sink used when no external collector or file sink is configured."""

    def emit(self, span: SpanRecord) -> None:
        return None


class InMemorySpanSink:
    """Thread-safe in-memory span sink for testing and local inspection."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.spans: list[SpanRecord] = []

    def emit(self, span: SpanRecord) -> None:
        with self._lock:
            self.spans.append(span)


class JsonlSpanSink:
    """Thread-safe structured JSONL file sink for local observability."""

    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)
        self._lock = threading.Lock()

    def emit(self, span: SpanRecord) -> None:
        line = span.model_dump_json() + "\n"
        with self._lock:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with self._path.open("a", encoding="utf-8") as handle:
                handle.write(line)


@dataclass
class _TraceState:
    trace_id: str
    span_stack: list[str] = field(default_factory=list)
    total_cost_usd: float = 0.0
    cost_lock: threading.Lock = field(default_factory=threading.Lock)

    def add_cost(self, cost_usd: float) -> None:
        with self.cost_lock:
            self.total_cost_usd = round(self.total_cost_usd + max(0.0, cost_usd), 8)


_ACTIVE_TRACE: contextvars.ContextVar[_TraceState | None] = contextvars.ContextVar(
    "reburn_active_trace",
    default=None,
)


class ActiveSpan:
    """Mutable handle for an in-flight span."""

    def __init__(
        self,
        *,
        trace_id: str,
        span_id: str,
        parent_span_id: str | None,
        name: str,
        attributes: dict[str, Any] | None = None,
    ) -> None:
        self.trace_id = trace_id
        self.span_id = span_id
        self.parent_span_id = parent_span_id
        self.name = name
        self.status: SpanStatus = "ok"
        self.attributes: dict[str, Any] = dict(attributes or {})

    def set_attribute(self, key: str, value: Any) -> None:
        self.attributes[key] = value

    def set_status(self, status: SpanStatus) -> None:
        self.status = status


def _new_trace_id() -> str:
    return uuid.uuid4().hex


def _new_span_id() -> str:
    return uuid.uuid4().hex[:16]


class Tracer:
    """Fail-safe, privacy-aware tracer with root/child span hierarchy and cost aggregation."""

    def __init__(
        self,
        sink: SpanSink | None = None,
        *,
        app_version: str = "0.1.0",
        trace_content_enabled: bool = False,
        content_sanitizer: Callable[[str], str] | None = None,
    ) -> None:
        self._sink: SpanSink = sink if sink is not None else NullSpanSink()
        self._app_version = app_version
        self._trace_content_enabled = trace_content_enabled
        self._content_sanitizer = content_sanitizer

    @property
    def trace_content_enabled(self) -> bool:
        return self._trace_content_enabled

    def sanitize_text(self, text: str) -> str | None:
        """Return sanitized text only when content tracing is enabled; otherwise None."""
        if not self._trace_content_enabled:
            return None
        if self._content_sanitizer is None:
            return text
        try:
            return self._content_sanitizer(text)
        except Exception:
            logger.debug("Content sanitizer failed; omitting text from trace", exc_info=True)
            return None

    def _emit_fail_safe(self, span: SpanRecord) -> None:
        try:
            self._sink.emit(span)
        except Exception:
            logger.debug("Trace sink emit failed for span %s", span.name, exc_info=True)

    @contextmanager
    def start_root_span(
        self,
        name: str,
        *,
        session_id: str | None = None,
        tenant_id: str | None = None,
        app_version: str | None = None,
        attributes: dict[str, Any] | None = None,
    ) -> Iterator[ActiveSpan]:
        """Start a root span (e.g. agent.run or rag.answer) and bind trace context."""
        trace_id = _new_trace_id()
        span_id = _new_span_id()
        state = _TraceState(trace_id=trace_id, span_stack=[span_id])
        token = _ACTIVE_TRACE.set(state)

        start_ns = time.time_ns()
        start_mono = time.monotonic()
        span = ActiveSpan(
            trace_id=trace_id,
            span_id=span_id,
            parent_span_id=None,
            name=name,
            attributes=attributes,
        )
        try:
            yield span
        except Exception:
            span.set_status("error")
            raise
        finally:
            _ACTIVE_TRACE.reset(token)
            end_ns = time.time_ns()
            total_latency_ms = round((time.monotonic() - start_mono) * 1000.0, 3)
            merged_attrs = {
                **span.attributes,
                "trace_id": trace_id,
                "session_id": session_id,
                "tenant_id": tenant_id,
                "app_version": app_version or self._app_version,
                "total_latency_ms": total_latency_ms,
                "total_cost_usd": state.total_cost_usd,
                "status": span.status,
            }
            record = SpanRecord(
                trace_id=trace_id,
                span_id=span_id,
                parent_span_id=None,
                name=name,
                start_time_ns=start_ns,
                end_time_ns=end_ns,
                duration_ms=total_latency_ms,
                status=span.status,
                attributes=merged_attrs,
            )
            self._emit_fail_safe(record)

    @contextmanager
    def start_child_span(
        self,
        name: str,
        *,
        attributes: dict[str, Any] | None = None,
    ) -> Iterator[ActiveSpan]:
        """Start a child span attached to the active root/parent span if present."""
        state = _ACTIVE_TRACE.get()
        trace_id = state.trace_id if state is not None else _new_trace_id()
        parent_span_id = state.span_stack[-1] if (state is not None and state.span_stack) else None
        span_id = _new_span_id()

        if state is not None:
            state.span_stack.append(span_id)

        start_ns = time.time_ns()
        start_mono = time.monotonic()
        span = ActiveSpan(
            trace_id=trace_id,
            span_id=span_id,
            parent_span_id=parent_span_id,
            name=name,
            attributes=attributes,
        )
        try:
            yield span
        except Exception:
            span.set_status("error")
            raise
        finally:
            if state is not None and state.span_stack and state.span_stack[-1] == span_id:
                state.span_stack.pop()
            end_ns = time.time_ns()
            latency_ms = round((time.monotonic() - start_mono) * 1000.0, 3)
            merged_attrs = {
                **span.attributes,
                "latency_ms": latency_ms,
                "status": span.status,
            }
            cost_val = merged_attrs.get("cost_usd")
            if state is not None and isinstance(cost_val, (int, float)):
                state.add_cost(float(cost_val))

            record = SpanRecord(
                trace_id=trace_id,
                span_id=span_id,
                parent_span_id=parent_span_id,
                name=name,
                start_time_ns=start_ns,
                end_time_ns=end_ns,
                duration_ms=latency_ms,
                status=span.status,
                attributes=merged_attrs,
            )
            self._emit_fail_safe(record)
