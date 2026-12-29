from collections.abc import Mapping, Sequence

from app.personas.domain import AgentMessage, ToolSpec


def format_tool_descriptions_prefix(tools: Sequence[ToolSpec]) -> str:
    """Render deterministic, sorted MCP tool descriptions for the static system prefix."""
    if not tools:
        return ""
    lines = ["AVAILABLE TOOLS"]
    for spec in sorted(tools, key=lambda t: t.name):
        lines.append(f"- {spec.name}: {spec.description}")
    return "\n".join(lines)


def build_cache_friendly_messages(
    *,
    static_system_prompt: str,
    tools: Sequence[ToolSpec] = (),
    history: Sequence[Mapping[str, str]] = (),
    dynamic_context: str = "",
    user_message: str,
) -> list[AgentMessage]:
    """Assemble messages for KV/Prompt Caching: static prefix first, dynamic context last.

    - Strictly places static system instructions and sorted tool descriptions at index 0.
    - Never embeds dynamic timestamps or request_id in the system prefix.
    - Appends conversation history, dynamic RAG context, and current user message at the end.
    """
    tool_prefix = format_tool_descriptions_prefix(tools)
    system_parts = [static_system_prompt.strip()]
    if tool_prefix:
        system_parts.append(tool_prefix)
    messages: list[AgentMessage] = [
        AgentMessage(role="system", content="\n\n".join(part for part in system_parts if part)),
    ]

    for turn in history:
        role = turn.get("role")
        content = turn.get("content", "")
        if not content:
            continue
        if role == "user":
            messages.append(AgentMessage(role="user", content=content))
        elif role == "assistant":
            messages.append(AgentMessage(role="assistant", content=content))

    trailing_parts = [part.strip() for part in (dynamic_context, user_message) if part and part.strip()]
    if trailing_parts:
        messages.append(AgentMessage(role="user", content="\n\n".join(trailing_parts)))

    return messages
