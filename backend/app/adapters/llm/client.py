import asyncio
import json
import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping, Sequence
from typing import Any

import httpx2
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from app.core.config import redact_secrets

logger = logging.getLogger(__name__)

_TRANSIENT_STATUS_CODES = frozenset({429, 500, 502, 503, 504})
_NON_RETRYABLE_STATUS_CODES = frozenset({400, 401, 403})


class LLMClientError(Exception):
    """Base exception for OpenAI-compatible LLM transport errors."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class LLMNonRetryableError(LLMClientError):
    """Raised immediately for client/auth errors (400, 401, 403) without retrying."""


class LLMTransientError(LLMClientError):
    """Raised when transient errors (429, 5xx, network/timeout) exhaust retries."""


class LLMEmptyResponseError(LLMClientError):
    """Raised when the LLM returns None, empty, or malformed message content."""


class LLMToolCall(BaseModel):
    """Normalized tool call returned by an OpenAI-compatible chat completion."""

    model_config = ConfigDict(frozen=True)

    id: str
    name: str
    arguments_json: str


class LLMCompletionResult(BaseModel):
    """Normalized result and token/latency telemetry from a chat completion call."""

    model_config = ConfigDict(frozen=True)

    content: str
    model: str
    latency_ms: float
    input_tokens: int
    output_tokens: int
    tool_calls: list[LLMToolCall] = Field(default_factory=list)


class OpenAICompatibleLLMClient:
    """Async OpenAI-compatible HTTP client with timeouts, bounded retries, and safe telemetry."""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: SecretStr | None,
        model: str,
        timeout_seconds: float = 30.0,
        connect_timeout_seconds: float = 5.0,
        max_retries: int = 2,
        backoff_base_seconds: float = 0.5,
        max_tokens: int = 1024,
        transport: httpx2.AsyncBaseTransport | None = None,
        sleep_fn: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if connect_timeout_seconds <= 0:
            raise ValueError("connect_timeout_seconds must be positive")
        if max_retries < 0:
            raise ValueError("max_retries must be non-negative")
        if max_tokens <= 0:
            raise ValueError("max_tokens must be positive")

        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._model = model
        self._timeout = httpx2.Timeout(
            timeout=timeout_seconds,
            connect=min(connect_timeout_seconds, timeout_seconds),
            read=timeout_seconds,
        )
        self._max_retries = max_retries
        self._backoff_base_seconds = backoff_base_seconds
        self._max_tokens = max_tokens
        self._transport = transport
        self._sleep_fn = sleep_fn

    def _build_headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self._api_key is not None:
            raw_key = self._api_key.get_secret_value()
            if raw_key:
                headers["Authorization"] = f"Bearer {raw_key}"
        return headers

    def _safe_error_message(self, text: str) -> str:
        return redact_secrets(text, [self._api_key])

    def _build_payload(
        self,
        messages: Sequence[Mapping[str, Any]],
        *,
        max_tokens: int | None,
        response_format: dict[str, Any] | None,
        tools: Sequence[Mapping[str, Any]] | None,
        tool_choice: str | Mapping[str, Any] | None,
    ) -> dict[str, Any]:
        resolved_max_tokens = max_tokens if max_tokens is not None else self._max_tokens
        if resolved_max_tokens <= 0:
            raise ValueError("max_tokens must be positive")

        payload: dict[str, Any] = {
            "model": self._model,
            "messages": [dict(m) for m in messages],
            "max_tokens": resolved_max_tokens,
        }
        if response_format is not None:
            payload["response_format"] = response_format
        if tools is not None:
            payload["tools"] = [dict(t) for t in tools]
        if tool_choice is not None:
            payload["tool_choice"] = dict(tool_choice) if isinstance(tool_choice, Mapping) else tool_choice
        return payload

    def _build_result(self, data: dict[str, Any], started_at: float) -> LLMCompletionResult:
        content, tool_calls = _extract_message(data)
        usage = data.get("usage") or {}
        input_tokens = int(usage.get("prompt_tokens") or 0)
        output_tokens = int(usage.get("completion_tokens") or 0)
        resolved_model = str(data.get("model") or self._model)
        latency_ms = round((time.monotonic() - started_at) * 1000.0, 2)

        logger.info(
            "llm.chat_completion model=%s latency_ms=%.2f input_tokens=%d output_tokens=%d",
            resolved_model,
            latency_ms,
            input_tokens,
            output_tokens,
        )
        return LLMCompletionResult(
            content=content,
            model=resolved_model,
            latency_ms=latency_ms,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            tool_calls=tool_calls,
        )

    async def chat_completion(
        self,
        messages: Sequence[Mapping[str, Any]],
        *,
        max_tokens: int | None = None,
        response_format: dict[str, Any] | None = None,
        tools: Sequence[Mapping[str, Any]] | None = None,
        tool_choice: str | Mapping[str, Any] | None = None,
    ) -> LLMCompletionResult:
        """Execute POST /chat/completions with bounded retries and safe metric logging."""
        payload = self._build_payload(
            messages,
            max_tokens=max_tokens,
            response_format=response_format,
            tools=tools,
            tool_choice=tool_choice,
        )
        url = f"{self._base_url}/chat/completions"
        headers = self._build_headers()
        started_at = time.monotonic()

        async with httpx2.AsyncClient(timeout=self._timeout, transport=self._transport) as client:
            last_error: LLMTransientError | None = None
            for attempt in range(self._max_retries + 1):
                try:
                    response = await client.post(url, json=payload, headers=headers)
                except (httpx2.TimeoutException, httpx2.NetworkError, httpx2.TransportError) as exc:
                    safe_detail = self._safe_error_message(str(exc))
                    last_error = LLMTransientError(f"LLM transport failure: {safe_detail}")
                    if attempt < self._max_retries:
                        await self._sleep_fn(self._backoff_base_seconds * (2**attempt))
                        continue
                    raise last_error from exc

                status = response.status_code
                if status in _NON_RETRYABLE_STATUS_CODES or (400 <= status < 500 and status != 429):
                    raise LLMNonRetryableError(
                        f"LLM request failed with non-retryable status {status}",
                        status_code=status,
                    )

                if status in _TRANSIENT_STATUS_CODES or status >= 500:
                    last_error = LLMTransientError(
                        f"LLM request failed with transient status {status}",
                        status_code=status,
                    )
                    if attempt < self._max_retries:
                        await self._sleep_fn(self._backoff_base_seconds * (2**attempt))
                        continue
                    raise last_error

                return self._build_result(response.json(), started_at)

        raise last_error or LLMTransientError("LLM request failed after retries")

    async def _consume_stream(
        self,
        response: httpx2.Response,
        started_at: float,
    ) -> AsyncIterator[str]:
        yielded_any = False
        resolved_model = self._model
        input_tokens = 0
        output_tokens = 0
        async for line in response.aiter_lines():
            chunk_data = _parse_stream_line(line)
            if chunk_data is None:
                continue
            if chunk_data.get("model"):
                resolved_model = str(chunk_data["model"])
            usage = chunk_data.get("usage")
            if isinstance(usage, dict):
                input_tokens = int(usage.get("prompt_tokens") or input_tokens)
                output_tokens = int(usage.get("completion_tokens") or output_tokens)
            delta = _extract_stream_delta(chunk_data)
            if delta:
                yielded_any = True
                yield delta

        if not yielded_any:
            raise LLMEmptyResponseError("LLM stream returned empty content")

        latency_ms = round((time.monotonic() - started_at) * 1000.0, 2)
        logger.info(
            "llm.stream_chat_completion model=%s latency_ms=%.2f input_tokens=%d output_tokens=%d",
            resolved_model,
            latency_ms,
            input_tokens,
            output_tokens,
        )

    async def stream_chat_completion(
        self,
        messages: Sequence[Mapping[str, Any]],
        *,
        max_tokens: int | None = None,
    ) -> AsyncIterator[str]:
        """Stream text deltas from POST /chat/completions with stream=True and bounded retries."""
        payload = self._build_payload(
            messages,
            max_tokens=max_tokens,
            response_format=None,
            tools=None,
            tool_choice=None,
        )
        payload["stream"] = True

        url = f"{self._base_url}/chat/completions"
        headers = self._build_headers()
        started_at = time.monotonic()

        async with httpx2.AsyncClient(timeout=self._timeout, transport=self._transport) as client:
            for attempt in range(self._max_retries + 1):
                try:
                    async with client.stream("POST", url, json=payload, headers=headers) as response:
                        status = response.status_code
                        if status in _NON_RETRYABLE_STATUS_CODES or (400 <= status < 500 and status != 429):
                            raise LLMNonRetryableError(
                                f"LLM stream failed with non-retryable status {status}",
                                status_code=status,
                            )
                        if status in _TRANSIENT_STATUS_CODES or status >= 500:
                            err = LLMTransientError(
                                f"LLM stream failed with transient status {status}",
                                status_code=status,
                            )
                            if attempt < self._max_retries:
                                await self._sleep_fn(self._backoff_base_seconds * (2**attempt))
                                continue
                            raise err

                        async for delta in self._consume_stream(response, started_at):
                            yield delta
                        return
                except (httpx2.TimeoutException, httpx2.NetworkError, httpx2.TransportError) as exc:
                    safe_detail = self._safe_error_message(str(exc))
                    last_error = LLMTransientError(f"LLM stream transport failure: {safe_detail}")
                    if attempt < self._max_retries:
                        await self._sleep_fn(self._backoff_base_seconds * (2**attempt))
                        continue
                    raise last_error from exc


def _parse_stream_line(line: str) -> dict[str, Any] | None:
    stripped = line.strip()
    if not stripped.startswith("data:"):
        return None
    raw = stripped[5:].strip()
    if not raw or raw == "[DONE]":
        return None
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise LLMEmptyResponseError("LLM stream returned malformed JSON chunk") from exc
    if not isinstance(parsed, dict):
        raise LLMEmptyResponseError("LLM stream chunk must be a JSON object")
    return parsed


def _extract_stream_delta(chunk: dict[str, Any]) -> str:
    choices = chunk.get("choices")
    if not isinstance(choices, list) or not choices:
        return ""
    delta = choices[0].get("delta")
    if not isinstance(delta, dict):
        return ""
    content = delta.get("content")
    return content if isinstance(content, str) else ""


def _parse_tool_calls(raw_tool_calls: Any) -> list[LLMToolCall]:
    if not isinstance(raw_tool_calls, list) or not raw_tool_calls:
        return []
    parsed: list[LLMToolCall] = []
    for item in raw_tool_calls:
        if not isinstance(item, dict):
            raise LLMEmptyResponseError("LLM response returned malformed tool_call")
        call_id = item.get("id")
        func = item.get("function")
        if not isinstance(call_id, str) or not call_id or not isinstance(func, dict):
            raise LLMEmptyResponseError("LLM response returned malformed tool_call")
        name = func.get("name")
        arguments = func.get("arguments")
        if not isinstance(name, str) or not name or not isinstance(arguments, str):
            raise LLMEmptyResponseError("LLM response returned malformed tool_call function")
        parsed.append(LLMToolCall(id=call_id, name=name, arguments_json=arguments))
    return parsed


def _extract_message(data: dict[str, Any]) -> tuple[str, list[LLMToolCall]]:
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        raise LLMEmptyResponseError("LLM response missing choices")
    message = choices[0].get("message")
    if not isinstance(message, dict):
        raise LLMEmptyResponseError("LLM response returned None content")

    tool_calls = _parse_tool_calls(message.get("tool_calls"))
    content = message.get("content")
    if tool_calls:
        return (content if isinstance(content, str) else "", tool_calls)

    if content is None:
        raise LLMEmptyResponseError("LLM response returned None content")
    if not isinstance(content, str) or not content.strip():
        raise LLMEmptyResponseError("LLM response returned empty message content")
    return (content, [])
