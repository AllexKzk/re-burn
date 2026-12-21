from typing import Any

import httpx2
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.server.mcpserver import MCPServer
from mcp.types import CallToolResult, TextContent
from mcp.types import Tool as MCPTool

from app.personas.domain import ToolResult, ToolSpec


def _mcp_tool_to_spec(tool: MCPTool) -> ToolSpec:
    """Translate an MCP Tool + ToolAnnotations into a domain ToolSpec."""
    annotations = tool.annotations
    is_destructive = bool(annotations and annotations.destructive_hint)
    read_only = (
        bool(annotations.read_only_hint)
        if annotations and annotations.read_only_hint is not None
        else not is_destructive
    )
    return ToolSpec(
        name=tool.name,
        description=tool.description or tool.name,
        parameters=dict(tool.input_schema),
        is_destructive=is_destructive,
        read_only=read_only,
    )


def _call_tool_result_to_tool_result(tool_name: str, result: object) -> ToolResult:
    """Normalize an MCP CallToolResult into a domain ToolResult."""
    if not isinstance(result, CallToolResult):
        return ToolResult(
            tool_name=tool_name,
            output="Error: Tool requested unsupported interactive input",
            is_error=True,
        )
    parts: list[str] = []
    for block in result.content:
        if isinstance(block, TextContent):
            parts.append(block.text)
        else:
            parts.append(str(block))
    return ToolResult(
        tool_name=tool_name,
        output="\n".join(parts),
        is_error=bool(result.is_error),
    )


class MCPToolExecutorAdapter:
    """ToolExecutorPort adapter backed by an in-process RE:BURN MCPServer."""

    def __init__(self, server: MCPServer) -> None:
        self._server = server

    async def list_tools(self) -> list[ToolSpec]:
        """Discover tools from the MCP server, preserving safety annotations."""
        mcp_tools = await self._server.list_tools()
        return [_mcp_tool_to_spec(tool) for tool in mcp_tools]

    async def execute(self, tool_name: str, arguments: dict[str, Any]) -> ToolResult:
        """Invoke a tool on the MCP server and normalize its output into ToolResult."""
        result = await self._server.call_tool(tool_name, arguments)
        return _call_tool_result_to_tool_result(tool_name, result)


McpToolExecutorAdapter = MCPToolExecutorAdapter


class StreamableHttpMcpToolExecutorAdapter:
    """ToolExecutorPort adapter connecting to an MCP server over Streamable HTTP."""

    def __init__(
        self,
        url: str,
        *,
        http_client: httpx2.AsyncClient | None = None,
    ) -> None:
        self._url = url
        self._http_client = http_client

    async def list_tools(self) -> list[ToolSpec]:
        """Connect over Streamable HTTP, initialize session, and list MCP tools."""
        async with (
            streamable_http_client(self._url, http_client=self._http_client) as (
                read_stream,
                write_stream,
            ),
            ClientSession(read_stream, write_stream) as session,
        ):
            await session.initialize()
            result = await session.list_tools()
            return [_mcp_tool_to_spec(tool) for tool in result.tools]

    async def execute(self, tool_name: str, arguments: dict[str, Any]) -> ToolResult:
        """Connect over Streamable HTTP, initialize session, and invoke the MCP tool."""
        async with (
            streamable_http_client(self._url, http_client=self._http_client) as (
                read_stream,
                write_stream,
            ),
            ClientSession(read_stream, write_stream) as session,
        ):
            await session.initialize()
            result = await session.call_tool(tool_name, arguments)
            return _call_tool_result_to_tool_result(tool_name, result)
