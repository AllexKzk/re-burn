import asyncio
import random
from collections.abc import Awaitable, Callable, Sequence
from typing import Any

from pydantic import ValidationError

from app.adapters.llm.client import LLMNonRetryableError, LLMTransientError
from app.adapters.resilience.circuit_breaker import CircuitBreaker
from app.personas.application import LLMPort, LLMResponse
from app.personas.domain import AgentMessage, ToolSpec

_TRANSIENT_STATUS_CODES = frozenset({429, 502, 503, 504})
_NON_RETRYABLE_STATUS_CODES = frozenset({400, 401, 403})


class AllLLMProvidersFailedError(RuntimeError):
    """Raised when primary and fallback LLMPort providers fail and degradation is disabled."""


def is_transient_error(exc: Exception) -> bool:
    """Classify whether an error is transient (retryable) or non-retryable."""
    if isinstance(exc, (LLMNonRetryableError, PermissionError, ValueError, ValidationError)):
        return False
    status_code = getattr(exc, "status_code", None)
    if isinstance(status_code, int):
        if status_code in _NON_RETRYABLE_STATUS_CODES or (400 <= status_code < 500 and status_code != 429):
            return False
        if status_code in _TRANSIENT_STATUS_CODES or status_code >= 500:
            return True
    return isinstance(exc, (TimeoutError, asyncio.TimeoutError, LLMTransientError, ConnectionError, OSError))


class ResilientLLMAdapter:
    """LLMPort decorator: hard timeouts, exponential backoff+jitter, circuit breaker, fallback & degradation."""

    def __init__(
        self,
        primary: LLMPort,
        *,
        secondary: LLMPort | None = None,
        circuit_breaker: CircuitBreaker | None = None,
        primary_model: str = "primary",
        secondary_model: str = "secondary",
        timeout_seconds: float = 15.0,
        max_retries: int = 2,
        backoff_base_seconds: float = 0.25,
        jitter_ratio: float = 0.25,
        graceful_degradation: bool = True,
        sleep_fn: Callable[[float], Awaitable[None]] = asyncio.sleep,
        rand_fn: Callable[[], float] = random.random,
    ) -> None:
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if max_retries < 0:
            raise ValueError("max_retries must be non-negative")
        if backoff_base_seconds < 0:
            raise ValueError("backoff_base_seconds must be non-negative")
        if jitter_ratio < 0:
            raise ValueError("jitter_ratio must be non-negative")

        self._primary = primary
        self._secondary = secondary
        self._circuit_breaker = circuit_breaker if circuit_breaker is not None else CircuitBreaker()
        self._primary_model = primary_model
        self._secondary_model = secondary_model
        self._timeout_seconds = timeout_seconds
        self._max_retries = max_retries
        self._backoff_base_seconds = backoff_base_seconds
        self._jitter_ratio = jitter_ratio
        self._graceful_degradation = graceful_degradation
        self._sleep_fn = sleep_fn
        self._rand_fn = rand_fn
        self.last_usage: dict[str, Any] | None = None

    def _compute_backoff_delay(self, attempt: int) -> float:
        base = self._backoff_base_seconds * (2**attempt)
        jitter = base * self._jitter_ratio * self._rand_fn()
        return float(base + jitter)

    async def _call_with_retries(
        self,
        port: LLMPort,
        messages: Sequence[AgentMessage],
        tools: Sequence[ToolSpec],
    ) -> LLMResponse:
        last_exc: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                return await asyncio.wait_for(
                    port.complete(messages, tools),
                    timeout=self._timeout_seconds,
                )
            except Exception as exc:
                if not is_transient_error(exc):
                    raise
                last_exc = exc
                if attempt < self._max_retries:
                    await self._sleep_fn(self._compute_backoff_delay(attempt))
        if last_exc is None:
            raise RuntimeError("Retry loop exited without a recorded exception")
        raise last_exc

    def _record_usage(
        self,
        port: LLMPort,
        *,
        default_model: str,
        fallback_used: bool,
        finish_reason: str | None = None,
    ) -> None:
        inner_usage = getattr(port, "last_usage", None)
        if isinstance(inner_usage, dict):
            self.last_usage = {
                **inner_usage,
                "model": inner_usage.get("model") or default_model,
                "fallback_used": fallback_used,
            }
            if finish_reason is not None:
                self.last_usage["finish_reason"] = finish_reason
        else:
            self.last_usage = {
                "model": default_model,
                "fallback_used": fallback_used,
            }
            if finish_reason is not None:
                self.last_usage["finish_reason"] = finish_reason

    async def complete(
        self,
        messages: Sequence[AgentMessage],
        tools: Sequence[ToolSpec],
    ) -> LLMResponse:
        primary_error: Exception | None = None

        if self._circuit_breaker.allow_request():
            try:
                response = await self._call_with_retries(self._primary, messages, tools)
                self._circuit_breaker.record_success()
                self._record_usage(
                    self._primary,
                    default_model=self._primary_model,
                    fallback_used=False,
                )
                return response
            except Exception as exc:
                if not is_transient_error(exc):
                    raise
                self._circuit_breaker.record_failure()
                primary_error = exc

        if self._secondary is not None:
            try:
                response = await self._call_with_retries(self._secondary, messages, tools)
                self._record_usage(
                    self._secondary,
                    default_model=self._secondary_model,
                    fallback_used=True,
                )
                return response
            except Exception as exc:
                if not is_transient_error(exc):
                    raise
                primary_error = exc

        if self._graceful_degradation:
            self.last_usage = {
                "model": "degraded",
                "input_tokens": 0,
                "output_tokens": 0,
                "cached_tokens": 0,
                "finish_reason": "degraded",
                "fallback_used": True,
            }
            return LLMResponse(
                content=(
                    "[degraded] AI-сервис временно недоступен; "
                    "ответ не может быть сгенерирован."
                ),
                tool_calls=(),
                tokens_used=0,
            )

        raise AllLLMProvidersFailedError("Primary and fallback LLM providers failed") from primary_error
