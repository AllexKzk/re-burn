from collections.abc import Sequence
from typing import Any

from app.adapters.guardrails.input_guard import (
    DEFAULT_MAX_INPUT_CHARS,
    validate_user_input,
)
from app.adapters.guardrails.output_guard import (
    DEFAULT_SYSTEM_PROMPT_MARKERS,
    guard_output_text,
)
from app.adapters.guardrails.redactor import before_llm
from app.personas.application import LLMPort, LLMResponse
from app.personas.domain import AgentMessage, ToolSpec


class GuardrailedLLMAdapter:
    """LLMPort decorator combining Input Guard, before_llm PII/Secret redaction, and Output Guard."""

    def __init__(
        self,
        inner: LLMPort,
        *,
        max_input_chars: int = DEFAULT_MAX_INPUT_CHARS,
        system_prompt_markers: Sequence[str] = DEFAULT_SYSTEM_PROMPT_MARKERS,
        known_secrets: Sequence[str] = (),
        block_on_output_leak: bool = True,
    ) -> None:
        self._inner = inner
        self._max_input_chars = max_input_chars
        self._system_prompt_markers = tuple(system_prompt_markers)
        self._known_secrets = tuple(known_secrets)
        self._block_on_output_leak = block_on_output_leak
        self.last_usage: dict[str, Any] | None = None

    async def complete(
        self,
        messages: Sequence[AgentMessage],
        tools: Sequence[ToolSpec],
    ) -> LLMResponse:
        sanitized_messages: list[AgentMessage] = []
        last_user_idx = max(
            (i for i, msg in enumerate(messages) if msg.role == "user"),
            default=-1,
        )

        for idx, msg in enumerate(messages):
            content = msg.content
            if idx == last_user_idx and msg.role == "user":
                content = validate_user_input(content, max_chars=self._max_input_chars)
            if msg.role != "system":
                content = before_llm(content)
            sanitized_messages.append(msg.model_copy(update={"content": content}))

        response = await self._inner.complete(sanitized_messages, tools)

        inner_usage = getattr(self._inner, "last_usage", None)
        if isinstance(inner_usage, dict):
            self.last_usage = dict(inner_usage)

        safe_content = guard_output_text(
            response.content,
            system_prompt_markers=self._system_prompt_markers,
            known_secrets=self._known_secrets,
            block_on_leak=self._block_on_output_leak,
        )
        return response.model_copy(update={"content": safe_content})
