import re
from collections.abc import Collection
from typing import Any

from app.personas.application import ToolExecutorPort
from app.personas.domain import ToolResult, ToolSpec

_DEFAULT_MAX_ARG_CHARS = 2_000
_PATH_TRAVERSAL_RE = re.compile(r"(?:^|[\\/])\.\.(?:[\\/]|$)")
_SHELL_INJECTION_RE = re.compile(r"(?:[;&|`$]\s*(?:rm|cat|curl|wget|sh|bash)\b|\$\([^)]+\))", re.IGNORECASE)


class ToolArgumentValidationError(ValueError):
    """Raised when tool arguments fail Execution Guard safety validation."""


def validate_tool_arguments(
    arguments: dict[str, Any],
    *,
    max_arg_chars: int = _DEFAULT_MAX_ARG_CHARS,
) -> None:
    """Reject null bytes, path traversal, shell command payloads, and oversized strings."""
    for key, value in arguments.items():
        if not isinstance(key, str) or not key.strip():
            raise ToolArgumentValidationError("Tool argument key must be a non-empty string")
        _validate_value(key, value, max_arg_chars=max_arg_chars)


def _validate_value(key: str, value: Any, *, max_arg_chars: int) -> None:
    if isinstance(value, str):
        if "\x00" in value:
            raise ToolArgumentValidationError(f"Null byte rejected in argument '{key}'")
        if len(value) > max_arg_chars:
            raise ToolArgumentValidationError(
                f"Argument '{key}' exceeds max length of {max_arg_chars} characters"
            )
        if _PATH_TRAVERSAL_RE.search(value):
            raise ToolArgumentValidationError(f"Path traversal rejected in argument '{key}'")
        if _SHELL_INJECTION_RE.search(value):
            raise ToolArgumentValidationError(f"Shell injection pattern rejected in argument '{key}'")
    elif isinstance(value, list):
        for item in value:
            _validate_value(key, item, max_arg_chars=max_arg_chars)
    elif isinstance(value, dict):
        for sub_key, sub_val in value.items():
            _validate_value(f"{key}.{sub_key}", sub_val, max_arg_chars=max_arg_chars)


class GuardedToolExecutorAdapter:
    """Execution Guard around ToolExecutorPort: validates arguments and enforces HITL on destructive tools."""

    def __init__(
        self,
        inner: ToolExecutorPort,
        *,
        approved_tools: Collection[str] = (),
        max_arg_chars: int = _DEFAULT_MAX_ARG_CHARS,
    ) -> None:
        self._inner = inner
        self._approved_tools = set(approved_tools)
        self._max_arg_chars = max_arg_chars
        self._spec_cache: dict[str, ToolSpec] | None = None

    async def list_tools(self) -> list[ToolSpec]:
        specs = await self._inner.list_tools()
        self._spec_cache = {spec.name: spec for spec in specs}
        return specs

    async def execute(self, tool_name: str, arguments: dict[str, Any]) -> ToolResult:
        try:
            validate_tool_arguments(arguments, max_arg_chars=self._max_arg_chars)
        except ToolArgumentValidationError as exc:
            return ToolResult(
                tool_name=tool_name,
                output=f"Blocked by Execution Guard: {exc}",
                is_error=True,
            )

        if self._spec_cache is None:
            await self.list_tools()

        spec = self._spec_cache.get(tool_name) if self._spec_cache is not None else None
        if spec is not None and spec.is_destructive and tool_name not in self._approved_tools:
            return ToolResult(
                tool_name=tool_name,
                output=f"Blocked by Execution Guard: destructive tool '{tool_name}' requires HITL approval",
                is_error=True,
            )

        return await self._inner.execute(tool_name, arguments)
