from collections.abc import Sequence
from typing import Any

import pytest

from app.personas.application import AgentRunner, LLMResponse
from app.personas.domain import (
    AgentMessage,
    AgentState,
    ToolCallRequest,
    ToolResult,
    ToolSpec,
)


class ScriptedFakeLLM:
    """Deterministic fake LLMPort returning scripted responses per turn."""

    def __init__(self, responses: list[LLMResponse]) -> None:
        self._responses = list(responses)
        self.calls: list[list[AgentMessage]] = []

    async def complete(
        self,
        messages: Sequence[AgentMessage],
        tools: Sequence[ToolSpec],
    ) -> LLMResponse:
        self.calls.append(list(messages))
        if not self._responses:
            return LLMResponse(content="Fallback done", tokens_used=10)
        return self._responses.pop(0)


class FakeToolExecutor:
    """Deterministic fake ToolExecutorPort tracking all executed tool calls."""

    def __init__(self, specs: list[ToolSpec] | None = None) -> None:
        self._specs = specs or [
            ToolSpec(
                name="search_persona_memory",
                description="Search persona memory",
                parameters={"type": "object", "properties": {"query": {"type": "string"}}},
                is_destructive=False,
                read_only=True,
            ),
            ToolSpec(
                name="update_plot_price",
                description="Update cemetery plot price",
                parameters={"type": "object", "properties": {"price": {"type": "number"}}},
                is_destructive=True,
                read_only=False,
            ),
        ]
        self.executed: list[tuple[str, dict[str, Any]]] = []

    async def list_tools(self) -> list[ToolSpec]:
        return list(self._specs)

    async def execute(self, tool_name: str, arguments: dict[str, Any]) -> ToolResult:
        self.executed.append((tool_name, arguments))
        return ToolResult(tool_name=tool_name, output=f"ok:{tool_name}:{arguments}")


@pytest.mark.anyio
async def test_agent_runner_completes_after_tool_call() -> None:
    llm = ScriptedFakeLLM(
        [
            LLMResponse(
                tool_calls=(
                    ToolCallRequest(
                        call_id="c1",
                        tool_name="search_persona_memory",
                        arguments={"query": "childhood"},
                    ),
                ),
                tokens_used=50,
            ),
            LLMResponse(content="Grew up near the sea.", tokens_used=40),
        ]
    )
    executor = FakeToolExecutor()
    runner = AgentRunner(llm, executor)

    result = await runner.run("Where did the persona grow up?")

    assert result.stop_reason == "completed"
    assert result.final_answer == "Grew up near the sea."
    assert result.step_count == 2
    assert result.total_tokens == 90
    assert len(result.tool_history) == 1
    assert executor.executed == [("search_persona_memory", {"query": "childhood"})]


@pytest.mark.anyio
async def test_agent_runner_stops_on_max_steps_without_raising() -> None:
    llm = ScriptedFakeLLM(
        [
            LLMResponse(
                tool_calls=(
                    ToolCallRequest(
                        call_id=f"c{i}",
                        tool_name="search_persona_memory",
                        arguments={"query": f"q{i}"},
                    ),
                ),
                tokens_used=10,
            )
            for i in range(10)
        ]
    )
    executor = FakeToolExecutor()
    runner = AgentRunner(llm, executor, max_steps=4)

    result = await runner.run("Keep searching")

    assert result.stop_reason == "max_steps_reached"
    assert result.step_count == 4
    assert result.final_answer is None
    assert len(result.tool_history) == 4


@pytest.mark.anyio
async def test_agent_runner_stops_on_token_budget_exceeded() -> None:
    llm = ScriptedFakeLLM(
        [
            LLMResponse(
                tool_calls=(
                    ToolCallRequest(
                        call_id="c1",
                        tool_name="search_persona_memory",
                        arguments={"query": "q1"},
                    ),
                ),
                tokens_used=60,
            ),
            LLMResponse(content="Too expensive", tokens_used=50),
        ]
    )
    executor = FakeToolExecutor()
    runner = AgentRunner(llm, executor, max_total_tokens=100)

    result = await runner.run("Summarize everything")

    assert result.stop_reason == "budget_exceeded"
    assert result.step_count == 2
    assert result.total_tokens == 110
    assert result.final_answer is None


@pytest.mark.anyio
async def test_agent_runner_detects_doom_loop_on_three_identical_calls() -> None:
    llm = ScriptedFakeLLM(
        [
            LLMResponse(
                tool_calls=(
                    ToolCallRequest(
                        call_id="c1",
                        tool_name="search_persona_memory",
                        arguments={"query": "same", "limit": 3},
                    ),
                ),
                tokens_used=10,
            ),
            LLMResponse(
                tool_calls=(
                    ToolCallRequest(
                        call_id="c2",
                        tool_name="search_persona_memory",
                        arguments={"limit": 3, "query": "same"},
                    ),
                ),
                tokens_used=10,
            ),
            LLMResponse(
                tool_calls=(
                    ToolCallRequest(
                        call_id="c3",
                        tool_name="search_persona_memory",
                        arguments={"query": "same", "limit": 3},
                    ),
                ),
                tokens_used=10,
            ),
        ]
    )
    executor = FakeToolExecutor()
    runner = AgentRunner(llm, executor, max_steps=5, loop_threshold=3)

    result = await runner.run("Loop forever")

    assert result.stop_reason == "loop_detected"
    assert result.step_count == 3
    assert len(executor.executed) == 2


@pytest.mark.anyio
async def test_agent_runner_hitl_pauses_and_resumes_destructive_tool() -> None:
    llm = ScriptedFakeLLM(
        [
            LLMResponse(
                tool_calls=(
                    ToolCallRequest(
                        call_id="del-1",
                        tool_name="update_plot_price",
                        arguments={"price": 99.0},
                    ),
                ),
                tokens_used=25,
            ),
            LLMResponse(content="Plot price updated.", tokens_used=20),
        ]
    )
    executor = FakeToolExecutor()
    runner = AgentRunner(llm, executor)

    paused = await runner.run("Set plot price to 99")

    assert paused.stop_reason == "awaiting_approval"
    assert paused.pending_approval is not None
    assert paused.pending_approval.call_id == "del-1"
    assert paused.pending_approval.tool_name == "update_plot_price"
    assert executor.executed == []

    state = AgentState(
        goal=paused.goal,
        messages=paused.messages,
        step_count=paused.step_count,
        total_tokens=paused.total_tokens,
        tool_history=paused.tool_history,
        pending_approval=paused.pending_approval,
    )
    resumed = await runner.run(
        "Set plot price to 99",
        initial_state=state,
        approved_call_id="del-1",
    )

    assert resumed.stop_reason == "completed"
    assert resumed.final_answer == "Plot price updated."
    assert resumed.pending_approval is None
    assert executor.executed == [("update_plot_price", {"price": 99.0})]


@pytest.mark.anyio
async def test_agent_runner_handles_unknown_tool_gracefully() -> None:
    llm = ScriptedFakeLLM(
        [
            LLMResponse(
                tool_calls=(
                    ToolCallRequest(
                        call_id="u1",
                        tool_name="nonexistent_tool",
                        arguments={},
                    ),
                ),
                tokens_used=15,
            ),
            LLMResponse(content="Handled missing tool.", tokens_used=15),
        ]
    )
    executor = FakeToolExecutor()
    runner = AgentRunner(llm, executor)

    result = await runner.run("Try unknown tool")

    assert result.stop_reason == "completed"
    assert len(result.tool_history) == 1
    assert result.tool_history[0].is_error is True
    assert "Unknown tool" in result.tool_history[0].output
