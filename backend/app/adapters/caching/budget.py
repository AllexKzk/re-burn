import threading
import time
from collections import deque
from collections.abc import Callable, Sequence
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.adapters.observability.pricing import estimate_llm_cost_usd
from app.personas.application import LLMPort, LLMResponse
from app.personas.domain import AgentMessage, ToolSpec


class BudgetExceededError(RuntimeError):
    """Raised before an LLM call when a per-request or sliding-window budget cap is exceeded."""

    def __init__(self, message: str, *, reason: str, limit: float, current: float) -> None:
        super().__init__(message)
        self.reason = reason
        self.limit = limit
        self.current = current


class BudgetConfig(BaseModel):
    """Hard caps for per-request tokens/cost and sliding-window session/tenant/CI spend."""

    model_config = ConfigDict(frozen=True)

    max_request_cost_usd: float = Field(default=0.05, gt=0.0)
    max_input_tokens: int = Field(default=16_000, ge=1)
    max_output_tokens: int = Field(default=4_096, ge=1)
    max_session_cost_usd: float = Field(default=0.50, gt=0.0)
    window_seconds: float = Field(default=3600.0, gt=0.0)


class SlidingWindowBudgetTracker:
    """Thread-safe sliding-window USD spend tracker keyed by user, session, or CI run."""

    def __init__(
        self,
        *,
        window_seconds: float = 3600.0,
        clock_fn: Callable[[], float] = time.monotonic,
    ) -> None:
        if window_seconds <= 0:
            raise ValueError("window_seconds must be positive")
        self._window_seconds = window_seconds
        self._clock_fn = clock_fn
        self._lock = threading.Lock()
        self._events: dict[str, deque[tuple[float, float]]] = {}

    def _prune_locked(self, scope_key: str, now: float) -> deque[tuple[float, float]]:
        bucket = self._events.setdefault(scope_key, deque())
        cutoff = now - self._window_seconds
        while bucket and bucket[0][0] <= cutoff:
            bucket.popleft()
        return bucket

    def current_spend(self, scope_key: str) -> float:
        """Return total USD spent for `scope_key` inside the active sliding window."""
        now = self._clock_fn()
        with self._lock:
            bucket = self._prune_locked(scope_key, now)
            return round(sum(amount for _, amount in bucket), 8)

    def record_spend(self, scope_key: str, cost_usd: float) -> float:
        """Record spend for `scope_key` and return updated window total."""
        if cost_usd <= 0:
            return self.current_spend(scope_key)
        now = self._clock_fn()
        with self._lock:
            bucket = self._prune_locked(scope_key, now)
            bucket.append((now, cost_usd))
            return round(sum(amount for _, amount in bucket), 8)


def estimate_input_tokens(messages: Sequence[AgentMessage], tools: Sequence[ToolSpec]) -> int:
    """Conservative pre-flight token estimate (~4 chars/token) for budget enforcement."""
    msg_chars = sum(len(m.content) + len(m.role) for m in messages)
    tool_chars = sum(len(t.name) + len(t.description) + len(str(t.parameters)) for t in tools)
    total_chars = msg_chars + tool_chars
    return max(1, (total_chars + 3) // 4) if total_chars > 0 else 0


class BudgetGuardLLMAdapter:
    """LLMPort decorator enforcing hard token and USD cost caps before calling the LLM."""

    def __init__(
        self,
        inner: LLMPort,
        *,
        model_name: str,
        config: BudgetConfig | None = None,
        tracker: SlidingWindowBudgetTracker | None = None,
        scope_key: str = "default",
        max_output_tokens_requested: int | None = None,
    ) -> None:
        self._inner = inner
        self._model_name = model_name
        self._config = config if config is not None else BudgetConfig()
        self._tracker = (
            tracker
            if tracker is not None
            else SlidingWindowBudgetTracker(window_seconds=self._config.window_seconds)
        )
        self._scope_key = scope_key
        self._max_output_tokens_requested = max_output_tokens_requested
        self.last_usage: dict[str, Any] | None = None

    async def complete(
        self,
        messages: Sequence[AgentMessage],
        tools: Sequence[ToolSpec],
    ) -> LLMResponse:
        est_input_tokens = estimate_input_tokens(messages, tools)
        if est_input_tokens > self._config.max_input_tokens:
            raise BudgetExceededError(
                f"Estimated input tokens ({est_input_tokens}) exceed limit ({self._config.max_input_tokens})",
                reason="max_input_tokens",
                limit=float(self._config.max_input_tokens),
                current=float(est_input_tokens),
            )

        requested_output = (
            self._max_output_tokens_requested
            if self._max_output_tokens_requested is not None
            else self._config.max_output_tokens
        )
        if requested_output > self._config.max_output_tokens:
            raise BudgetExceededError(
                f"Requested output tokens ({requested_output}) exceed limit ({self._config.max_output_tokens})",
                reason="max_output_tokens",
                limit=float(self._config.max_output_tokens),
                current=float(requested_output),
            )

        est_request_cost = estimate_llm_cost_usd(
            self._model_name,
            input_tokens=est_input_tokens,
            output_tokens=requested_output,
        )
        if est_request_cost > self._config.max_request_cost_usd:
            raise BudgetExceededError(
                f"Estimated request cost (${est_request_cost:.6f}) exceeds cap (${self._config.max_request_cost_usd:.6f})",
                reason="max_request_cost_usd",
                limit=self._config.max_request_cost_usd,
                current=est_request_cost,
            )

        current_window_spend = self._tracker.current_spend(self._scope_key)
        if (current_window_spend + est_request_cost) > self._config.max_session_cost_usd:
            raise BudgetExceededError(
                (
                    f"Session/user budget exceeded for '{self._scope_key}': "
                    f"spent=${current_window_spend:.6f}, est_next=${est_request_cost:.6f}, "
                    f"cap=${self._config.max_session_cost_usd:.6f}"
                ),
                reason="max_session_cost_usd",
                limit=self._config.max_session_cost_usd,
                current=current_window_spend,
            )

        response = await self._inner.complete(messages, tools)

        inner_usage = getattr(self._inner, "last_usage", None)
        if isinstance(inner_usage, dict):
            self.last_usage = dict(inner_usage)
            actual_cost = inner_usage.get("cost_usd")
            if not isinstance(actual_cost, (int, float)):
                actual_cost = estimate_llm_cost_usd(
                    str(inner_usage.get("model") or self._model_name),
                    input_tokens=int(inner_usage.get("input_tokens") or est_input_tokens),
                    output_tokens=int(inner_usage.get("output_tokens") or 0),
                    cached_tokens=int(inner_usage.get("cached_tokens") or 0),
                )
        else:
            actual_cost = estimate_llm_cost_usd(
                self._model_name,
                input_tokens=est_input_tokens,
                output_tokens=max(0, response.tokens_used - est_input_tokens),
            )
            self.last_usage = {
                "model": self._model_name,
                "cost_usd": actual_cost,
            }

        self._tracker.record_spend(self._scope_key, float(actual_cost))
        return response
