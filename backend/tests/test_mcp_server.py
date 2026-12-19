import json
from collections.abc import Sequence
from pathlib import Path

import httpx2
import pytest
from mcp.types import CallToolResult, TextContent
from sqlalchemy.exc import OperationalError

from app.adapters.mcp import (
    MCPToolExecutorAdapter,
    StreamableHttpMcpToolExecutorAdapter,
    create_reburn_mcp_server,
)
from app.cemetery.storage import create_database, read_grid
from app.main import create_app
from app.personas.application import AgentRunner, LLMResponse, PersonaToolDispatcher
from app.personas.domain import (
    AgentMessage,
    AgentState,
    RetrievedFact,
    ToolCallRequest,
    ToolSpec,
)
from app.personas.infrastructure import FakePersonaReactionsAdapter


class _StaticMemoryAdapter:
    def __init__(self, facts: list[RetrievedFact]) -> None:
        self._facts = facts

    async def search_persona_memory(
        self,
        persona_id: str,
        query: str,
        limit: int,
    ) -> list[RetrievedFact]:
        return [f for f in self._facts if f.persona_id == persona_id][:limit]


class _ScriptedLLM:
    def __init__(self, responses: list[LLMResponse]) -> None:
        self._responses = list(responses)

    async def complete(
        self,
        messages: Sequence[AgentMessage],
        tools: Sequence[ToolSpec],
    ) -> LLMResponse:
        if not self._responses:
            return LLMResponse(content="Done", tokens_used=5)
        return self._responses.pop(0)


def _extract_text(result: object) -> str:
    assert isinstance(result, CallToolResult)
    assert result.content
    first = result.content[0]
    assert isinstance(first, TextContent)
    return first.text


@pytest.mark.anyio
async def test_mcp_server_exposes_tools_with_annotations_and_streamable_http(
    tmp_path: Path,
) -> None:
    engine = create_database(f"sqlite:///{tmp_path / 'cemetery.db'}")
    server = create_reburn_mcp_server(cemetery_engine=engine)

    tools = await server.list_tools()
    by_name = {t.name: t for t in tools}

    assert set(by_name) == {
        "search_persona_memory",
        "search_persona_reactions",
        "estimate_plot_valuation",
        "update_plot_price",
    }
    assert by_name["search_persona_memory"].annotations is not None
    assert by_name["search_persona_memory"].annotations.read_only_hint is True
    assert by_name["search_persona_memory"].annotations.destructive_hint is False

    assert by_name["update_plot_price"].annotations is not None
    assert by_name["update_plot_price"].annotations.read_only_hint is False
    assert by_name["update_plot_price"].annotations.destructive_hint is True
    assert by_name["update_plot_price"].annotations.idempotent_hint is True

    app = server.streamable_http_app()
    assert app is not None


@pytest.mark.anyio
async def test_mcp_persona_tools_actionable_errors_and_truncation(tmp_path: Path) -> None:
    engine = create_database(f"sqlite:///{tmp_path / 'cemetery.db'}")
    long_text = "A" * 400
    memory = _StaticMemoryAdapter(
        [
            RetrievedFact(
                fact_id="f1",
                persona_id="default",
                content=f"Email me at test@example.com {long_text}",
                score=0.95,
            )
        ]
    )
    dispatcher = PersonaToolDispatcher(
        memory_port=memory,
        reactions_port=FakePersonaReactionsAdapter(),
        max_output_chars=120,
    )
    server = create_reburn_mcp_server(
        dispatcher=dispatcher,
        cemetery_engine=engine,
        max_output_chars=120,
    )

    bad_id = _extract_text(
        await server.call_tool("search_persona_memory", {"persona_id": "../evil", "query": "home"})
    )
    assert "Invalid persona_id" in bad_id
    assert "default" in bad_id

    empty = _extract_text(
        await server.call_tool("search_persona_memory", {"persona_id": "other", "query": "home"})
    )
    assert "No biographical facts found" in empty
    assert "search_persona_reactions" in empty

    truncated = _extract_text(
        await server.call_tool("search_persona_memory", {"persona_id": "default", "query": "home"})
    )
    assert len(truncated) <= 120
    assert "[TRUNCATED]" in truncated
    assert "test@example.com" not in truncated


@pytest.mark.anyio
async def test_mcp_cemetery_tools_and_resources(tmp_path: Path) -> None:
    engine = create_database(f"sqlite:///{tmp_path / 'cemetery.db'}")
    server = create_reburn_mcp_server(cemetery_engine=engine)

    bad_coords = _extract_text(
        await server.call_tool("estimate_plot_valuation", {"x": 9, "y": 0})
    )
    assert "out of bounds" in bad_coords
    assert "reburn://cemetery/grid" in bad_coords

    estimate = json.loads(
        _extract_text(await server.call_tool("estimate_plot_valuation", {"x": 2, "y": 2}))
    )
    assert estimate["x"] == 2
    assert estimate["estimated_total"] >= 1.0

    # Read-only estimate did not mutate DB prices
    initial_rows = read_grid(engine)
    assert all(row["price"] == 1.0 for row in initial_rows)

    updated = json.loads(
        _extract_text(await server.call_tool("update_plot_price", {"x": 2, "y": 2, "price": 10.0}))
    )
    assert updated["status"] == "updated"
    assert updated["plot"]["price"] >= 10.0

    profile_contents = list(await server.read_resource("reburn://personas/default/profile"))
    assert hasattr(profile_contents[0], "content")
    profile_data = json.loads(str(profile_contents[0].content))
    assert profile_data["persona_id"] == "default"
    assert profile_data["tone"] == "warm"

    grid_contents = list(await server.read_resource("reburn://cemetery/grid"))
    assert hasattr(grid_contents[0], "content")
    grid_data = json.loads(str(grid_contents[0].content))
    assert len(grid_data["plots"]) == 25


@pytest.mark.anyio
async def test_agent_runner_with_mcp_executor_enforces_hitl(tmp_path: Path) -> None:
    engine = create_database(f"sqlite:///{tmp_path / 'cemetery.db'}")
    server = create_reburn_mcp_server(cemetery_engine=engine)
    executor = MCPToolExecutorAdapter(server)

    llm = _ScriptedLLM(
        [
            LLMResponse(
                tool_calls=(
                    ToolCallRequest(
                        call_id="c1",
                        tool_name="estimate_plot_valuation",
                        arguments={"x": 1, "y": 1},
                    ),
                ),
                tokens_used=20,
            ),
            LLMResponse(
                tool_calls=(
                    ToolCallRequest(
                        call_id="c2",
                        tool_name="update_plot_price",
                        arguments={"x": 1, "y": 1, "price": 25.0},
                    ),
                ),
                tokens_used=20,
            ),
            LLMResponse(content="Plot (1, 1) repriced to 25.0.", tokens_used=15),
        ]
    )
    runner = AgentRunner(llm, executor)

    paused = await runner.run("Evaluate and update plot (1, 1) to 25")
    assert paused.stop_reason == "awaiting_approval"
    assert paused.pending_approval is not None
    assert paused.pending_approval.tool_name == "update_plot_price"
    assert len(paused.tool_history) == 1  # estimate ran, update paused

    resumed = await runner.run(
        "Evaluate and update plot (1, 1) to 25",
        initial_state=AgentState(
            goal=paused.goal,
            messages=paused.messages,
            step_count=paused.step_count,
            total_tokens=paused.total_tokens,
            tool_history=paused.tool_history,
            pending_approval=paused.pending_approval,
        ),
        approved_call_id="c2",
    )
    assert resumed.stop_reason == "completed"
    assert resumed.final_answer == "Plot (1, 1) repriced to 25.0."
    assert len(resumed.tool_history) == 2


@pytest.mark.anyio
async def test_mcp_stdout_hygiene_and_no_secret_leakage_on_db_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    engine = create_database(f"sqlite:///{tmp_path / 'cemetery.db'}")
    server = create_reburn_mcp_server(cemetery_engine=engine)

    def _boom(_engine: object) -> list[dict[str, int | float]]:
        raise OperationalError(
            "SELECT 1",
            None,
            RuntimeError("postgresql://admin:super_secret_pw@db.internal:5432/reburn"),
        )

    monkeypatch.setattr("app.adapters.mcp.server.read_grid", _boom)

    tool_err = _extract_text(await server.call_tool("estimate_plot_valuation", {"x": 0, "y": 0}))
    assert "unavailable" in tool_err.lower()
    assert "super_secret_pw" not in tool_err
    assert "postgresql://" not in tool_err

    grid_res = list(await server.read_resource("reburn://cemetery/grid"))
    assert hasattr(grid_res[0], "content")
    grid_err = str(grid_res[0].content)
    assert "super_secret_pw" not in grid_err
    assert "postgresql://" not in grid_err

    captured = capsys.readouterr()
    assert captured.out == ""


@pytest.mark.anyio
async def test_mcp_resource_rejects_traversal_and_tools_reject_nan(tmp_path: Path) -> None:
    engine = create_database(f"sqlite:///{tmp_path / 'cemetery.db'}")
    server = create_reburn_mcp_server(cemetery_engine=engine)

    bad_profile = list(await server.read_resource("reburn://personas/bad..id/profile"))
    assert hasattr(bad_profile[0], "content")
    assert "Invalid persona_id" in str(bad_profile[0].content)

    nan_err = _extract_text(
        await server.call_tool("estimate_plot_valuation", {"x": 1, "y": 1, "base_price": float("nan")})
    )
    assert "base_price" in nan_err

    low_price_err = _extract_text(
        await server.call_tool("update_plot_price", {"x": 1, "y": 1, "price": 0.5})
    )
    assert "estimate_plot_valuation" in low_price_err


@pytest.mark.anyio
async def test_streamable_http_mcp_adapter_with_agent_runner(tmp_path: Path) -> None:
    engine = create_database(f"sqlite:///{tmp_path / 'cemetery.db'}")
    server = create_reburn_mcp_server(cemetery_engine=engine)
    asgi_app = server.streamable_http_app()

    async with asgi_app.router.lifespan_context(asgi_app):
        http_client = httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=asgi_app),
            base_url="http://127.0.0.1:8001",
        )
        async with http_client:
            executor = StreamableHttpMcpToolExecutorAdapter(
                "http://127.0.0.1:8001/mcp",
                http_client=http_client,
            )
            tools = await executor.list_tools()
            by_name = {t.name: t for t in tools}
            assert by_name["update_plot_price"].is_destructive is True
            assert by_name["estimate_plot_valuation"].is_destructive is False

            llm = _ScriptedLLM(
                [
                    LLMResponse(
                        tool_calls=(
                            ToolCallRequest(
                                call_id="http-1",
                                tool_name="estimate_plot_valuation",
                                arguments={"x": 0, "y": 0},
                            ),
                        ),
                        tokens_used=15,
                    ),
                    LLMResponse(content="Estimated over Streamable HTTP.", tokens_used=10),
                ]
            )
            runner = AgentRunner(llm, executor)
            result = await runner.run("Estimate plot (0, 0)")

            assert result.stop_reason == "completed"
            assert result.final_answer == "Estimated over Streamable HTTP."
            assert len(result.tool_history) == 1
            assert result.tool_history[0].tool_name == "estimate_plot_valuation"


@pytest.mark.anyio
async def test_fastapi_main_app_mounts_mcp_at_localhost_8000(tmp_path: Path) -> None:
    app = create_app(database_url=f"sqlite:///{tmp_path / 'main_cemetery.db'}")
    async with app.router.lifespan_context(app):
        http_client = httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=app),
            base_url="http://localhost:8000",
        )
        async with http_client:
            executor = StreamableHttpMcpToolExecutorAdapter(
                "http://localhost:8000/mcp",
                http_client=http_client,
            )
            tools = await executor.list_tools()
            assert {t.name for t in tools} == {
                "search_persona_memory",
                "search_persona_reactions",
                "estimate_plot_valuation",
                "update_plot_price",
            }
            res = await executor.execute("estimate_plot_valuation", {"x": 1, "y": 1})
            assert res.is_error is False
            assert '"estimated_total"' in res.output
