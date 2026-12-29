import asyncio
from typing import Any

from app.personas.application import ToolExecutorPort
from app.personas.domain import ToolResult, ToolSpec


class ResilientToolExecutorAdapter:
    """ToolExecutorPort decorator enforcing explicit hard timeouts on tool discovery and calls."""

    def __init__(
        self,
        inner: ToolExecutorPort,
        *,
        timeout_seconds: float = 10.0,
    ) -> None:
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        self._inner = inner
        self._timeout_seconds = timeout_seconds

    async def list_tools(self) -> list[ToolSpec]:
        return await asyncio.wait_for(
            self._inner.list_tools(),
            timeout=self._timeout_seconds,
        )

    async def execute(self, tool_name: str, arguments: dict[str, Any]) -> ToolResult:
        try:
            return await asyncio.wait_for(
                self._inner.execute(tool_name, arguments),
                timeout=self._timeout_seconds,
            )
        except TimeoutError:
            return ToolResult(
                tool_name=tool_name,
                output=f"Error: Tool '{tool_name}' timed out after {self._timeout_seconds:.1f}s",
                is_error=True,
            )
