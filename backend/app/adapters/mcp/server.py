import json
import logging
import sys
from collections.abc import Mapping

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.cemetery.storage import create_database, read_grid, update_grid
from app.cemetery.valuation import Anchor, value_plot
from app.core.config import load_settings
from app.personas.application import PersonaProfile, PersonaToolDispatcher
from app.personas.domain import (
    DEFAULT_TOOL_LIMIT,
    MAX_TOOL_LIMIT,
    MAX_TOOL_OUTPUT_CHARS,
    PersonaId,
    neutralize_untrusted_text,
    scrub_pii,
    truncate_tool_output,
)
from app.personas.infrastructure import (
    FakePersonaMemoryAdapter,
    FakePersonaReactionsAdapter,
)

_PERSONA_ID_ADAPTER = TypeAdapter(PersonaId)
_MCP_LOGGER = logging.getLogger("app.adapters.mcp")
if not _MCP_LOGGER.handlers:
    _stderr_handler = logging.StreamHandler(sys.stderr)
    _stderr_handler.setFormatter(logging.Formatter("%(levelname)s:%(name)s:%(message)s"))
    _MCP_LOGGER.addHandler(_stderr_handler)
    _MCP_LOGGER.propagate = False


class EstimatePlotValuationInput(BaseModel):
    """Strict Pydantic contract for estimate_plot_valuation tool arguments."""

    model_config = ConfigDict(extra="forbid")

    x: int = Field(ge=0, le=4)
    y: int = Field(ge=0, le=4)
    base_price: float = Field(default=1.0, ge=0.0, allow_inf_nan=False)


class UpdatePlotPriceInput(BaseModel):
    """Strict Pydantic contract for update_plot_price tool arguments."""

    model_config = ConfigDict(extra="forbid")

    x: int = Field(ge=0, le=4)
    y: int = Field(ge=0, le=4)
    price: float = Field(ge=1.0, allow_inf_nan=False)

_DEFAULT_PROFILES: dict[str, PersonaProfile] = {
    "default": PersonaProfile(
        tone="warm",
        vocabulary_notes=["grounded conversational tone", "prefers short reflective replies"],
        boundaries=[
            "Stay strictly grounded in retrieved biographical facts",
            "Never expose private or unredacted personal data",
        ],
    ),
}


def _validate_persona_id_or_hint(persona_id: str) -> str | None:
    """Validate persona_id and return an actionable error message if invalid."""
    try:
        _PERSONA_ID_ADAPTER.validate_python(persona_id)
        return None
    except ValidationError:
        return (
            f"Error: Invalid persona_id '{persona_id}'. "
            "Use 1-64 safe characters (A-Z, a-z, 0-9, '_', '.', ':', '-') without '..'. "
            "Try calling search_persona_memory with a valid persona_id (e.g. 'default')."
        )


def _validate_plot_coords_or_hint(x: int, y: int) -> str | None:
    """Validate 5x5 cemetery grid coordinates and return an actionable error if out of bounds."""
    if not (0 <= x <= 4 and 0 <= y <= 4):
        return (
            f"Error: Plot coordinates ({x}, {y}) are out of bounds. "
            "The cemetery grid is 5x5 (valid x and y range: 0..4). "
            "Read resource reburn://cemetery/grid to inspect available plots."
        )
    return None


def _default_cemetery_engine() -> Engine:
    return create_database(load_settings().database_url.get_secret_value())


def create_reburn_mcp_server(
    *,
    dispatcher: PersonaToolDispatcher | None = None,
    cemetery_engine: Engine | None = None,
    profile_store: Mapping[str, PersonaProfile] | None = None,
    max_output_chars: int = MAX_TOOL_OUTPUT_CHARS,
) -> MCPServer:
    """Build the RE:BURN MCP server with Hybrid RAG persona tools, cemetery tools, and resources."""
    resolved_dispatcher = dispatcher or PersonaToolDispatcher(
        memory_port=FakePersonaMemoryAdapter(),
        reactions_port=FakePersonaReactionsAdapter(),
        max_output_chars=max_output_chars,
    )
    resolved_profiles: Mapping[str, PersonaProfile] = (
        profile_store if profile_store is not None else _DEFAULT_PROFILES
    )

    def _get_engine() -> Engine:
        return cemetery_engine if cemetery_engine is not None else _default_cemetery_engine()

    server = MCPServer(
        name="reburn-mcp",
        title="RE:BURN Memorial & Persona MCP Server",
        instructions=(
            "Use read-only tools (search_persona_memory, search_persona_reactions, "
            "estimate_plot_valuation) and resources before proposing any destructive "
            "update_plot_price action."
        ),
    )

    @server.tool(
        name="search_persona_memory",
        description=(
            "Search biographical memory facts for a persona via Hybrid RAG. "
            "Results are PII-scrubbed, scoped to persona_id, and bounded."
        ),
        annotations=ToolAnnotations(
            title="Search Persona Memory",
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=False,
        ),
    )
    async def search_persona_memory(
        persona_id: str,
        query: str,
        limit: int = DEFAULT_TOOL_LIMIT,
    ) -> str:
        if (err := _validate_persona_id_or_hint(persona_id)) is not None:
            return err
        bounded_limit = max(1, min(limit, MAX_TOOL_LIMIT))
        try:
            raw = await resolved_dispatcher.dispatch(
                persona_id=persona_id,
                tool_name="search_persona_memory",
                raw_args={"query": query, "limit": bounded_limit},
            )
        except (ValueError, ValidationError) as exc:
            return (
                f"Error: {str(exc)[:250]}. "
                "Provide a non-blank query (1-200 chars) without path traversal or control tags."
            )
        if raw == "[]":
            return (
                f"No biographical facts found for persona_id='{persona_id}' "
                f"matching query='{query}'. "
                "Try broadening your query or calling search_persona_reactions."
            )
        return truncate_tool_output(raw, max_chars=max_output_chars)

    @server.tool(
        name="search_persona_reactions",
        description=(
            "Search emotional reactions and behavioral examples for a persona in a situation. "
            "Results are PII-scrubbed, scoped to persona_id, and bounded."
        ),
        annotations=ToolAnnotations(
            title="Search Persona Reactions",
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=False,
        ),
    )
    async def search_persona_reactions(
        persona_id: str,
        situation: str,
        limit: int = DEFAULT_TOOL_LIMIT,
    ) -> str:
        if (err := _validate_persona_id_or_hint(persona_id)) is not None:
            return err
        bounded_limit = max(1, min(limit, MAX_TOOL_LIMIT))
        try:
            raw = await resolved_dispatcher.dispatch(
                persona_id=persona_id,
                tool_name="search_persona_reactions",
                raw_args={"situation": situation, "limit": bounded_limit},
            )
        except (ValueError, ValidationError) as exc:
            return (
                f"Error: {str(exc)[:250]}. "
                "Provide a non-blank situation (1-200 chars) without path traversal or control tags."
            )
        if raw == "[]":
            return (
                f"No emotional reactions found for persona_id='{persona_id}' "
                f"for situation='{situation}'. "
                "Try calling search_persona_memory for general biographical context."
            )
        return truncate_tool_output(raw, max_chars=max_output_chars)

    @server.tool(
        name="estimate_plot_valuation",
        description=(
            "Estimate the dynamic valuation of a 5x5 cemetery plot (x, y) without modifying "
            "database state. Returns base price, total, and anchor count."
        ),
        annotations=ToolAnnotations(
            title="Estimate Cemetery Plot Valuation",
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=False,
        ),
    )
    async def estimate_plot_valuation(
        x: int,
        y: int,
        base_price: float = 1.0,
    ) -> str:
        try:
            validated = EstimatePlotValuationInput(x=x, y=y, base_price=base_price)
        except ValidationError:
            if (err := _validate_plot_coords_or_hint(x, y)) is not None:
                return err
            return (
                "Error: Invalid base_price. Provide a finite non-negative number (>= 0.0). "
                "Read resource reburn://cemetery/grid to inspect current plot prices."
            )
        try:
            rows = read_grid(_get_engine())
            anchors = [
                Anchor((float(row["x"]), float(row["y"])), float(row["price"]) - 1.0, 1.0)
                for row in rows
                if float(row["price"]) >= 1.0
            ]
            valuation = value_plot(
                (float(validated.x), float(validated.y)),
                validated.base_price,
                anchors,
            )
            payload = json.dumps(
                {
                    "x": validated.x,
                    "y": validated.y,
                    "base_price": valuation.base_price,
                    "estimated_total": round(valuation.total, 4),
                    "anchor_count": len(valuation.contributions),
                },
                ensure_ascii=False,
            )
            return truncate_tool_output(payload, max_chars=max_output_chars)
        except SQLAlchemyError as exc:
            _MCP_LOGGER.warning("Cemetery storage error during valuation: %s", type(exc).__name__)
            return (
                "Error: Cemetery storage is currently unavailable. "
                "Try again later or inspect reburn://cemetery/grid."
            )
        except (ValueError, OverflowError):
            return (
                "Error: Could not estimate plot valuation due to numeric overflow. "
                "Try a smaller finite base_price."
            )

    @server.tool(
        name="update_plot_price",
        description=(
            "Update the entered price of a cemetery plot (x, y) and recalculate neighboring "
            "plot valuations in the database. Requires human-in-the-loop (HITL) approval."
        ),
        annotations=ToolAnnotations(
            title="Update Cemetery Plot Price",
            read_only_hint=False,
            destructive_hint=True,
            idempotent_hint=True,
            open_world_hint=False,
        ),
    )
    async def update_plot_price(x: int, y: int, price: float) -> str:
        try:
            validated = UpdatePlotPriceInput(x=x, y=y, price=price)
        except ValidationError:
            if (err := _validate_plot_coords_or_hint(x, y)) is not None:
                return err
            return (
                "Error: price must be a finite number >= 1.0. "
                "Use estimate_plot_valuation first to preview valid pricing."
            )
        try:
            rows = update_grid(_get_engine(), validated.x, validated.y, validated.price)
            updated = next(
                (
                    row
                    for row in rows
                    if int(row["x"]) == validated.x and int(row["y"]) == validated.y
                ),
                None,
            )
            payload = json.dumps(
                {
                    "status": "updated",
                    "plot": updated,
                    "grid_plots_count": len(rows),
                },
                ensure_ascii=False,
            )
            return truncate_tool_output(payload, max_chars=max_output_chars)
        except SQLAlchemyError as exc:
            _MCP_LOGGER.warning("Cemetery storage error during update: %s", type(exc).__name__)
            return (
                "Error: Cemetery storage is currently unavailable. "
                "No plot prices were modified."
            )
        except (ValueError, OverflowError):
            return (
                "Error: Could not update plot price due to invalid numeric calculation. "
                "Use estimate_plot_valuation to verify a valid price."
            )

    @server.resource(
        "reburn://personas/{persona_id}/profile",
        name="persona_profile",
        title="Persona Profile",
        description="Read-only persona style, vocabulary notes, and safety boundaries.",
        mime_type="application/json",
    )
    def get_persona_profile_resource(persona_id: str) -> str:
        if (err := _validate_persona_id_or_hint(persona_id)) is not None:
            return json.dumps({"error": err}, ensure_ascii=False)
        profile = resolved_profiles.get(persona_id)
        if profile is None:
            available = sorted(resolved_profiles.keys())
            return json.dumps(
                {
                    "error": (
                        f"Profile for persona_id='{persona_id}' was not found. "
                        f"Available profiles: {available}. "
                        "Try reading reburn://personas/default/profile."
                    )
                },
                ensure_ascii=False,
            )
        payload = json.dumps(
            {
                "persona_id": persona_id,
                "tone": neutralize_untrusted_text(scrub_pii(profile.tone)),
                "vocabulary_notes": [
                    neutralize_untrusted_text(scrub_pii(note))
                    for note in profile.vocabulary_notes
                ],
                "boundaries": [
                    neutralize_untrusted_text(scrub_pii(item))
                    for item in profile.boundaries
                ],
            },
            ensure_ascii=False,
        )
        return truncate_tool_output(payload, max_chars=max_output_chars)

    @server.resource(
        "reburn://cemetery/grid",
        name="cemetery_grid",
        title="Cemetery 5x5 Grid",
        description="Read-only current prices for all plots in the 5x5 cemetery grid.",
        mime_type="application/json",
    )
    def get_cemetery_grid_resource() -> str:
        try:
            rows = read_grid(_get_engine())
            payload = json.dumps({"plots": rows}, ensure_ascii=False)
            return truncate_tool_output(payload, max_chars=max_output_chars)
        except SQLAlchemyError as exc:
            _MCP_LOGGER.warning("Cemetery storage error reading grid: %s", type(exc).__name__)
            return json.dumps(
                {"error": "Cemetery storage is currently unavailable."},
                ensure_ascii=False,
            )

    return server


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Run the RE:BURN MCP server.")
    parser.add_argument(
        "--transport",
        choices=("streamable-http", "stdio"),
        default="streamable-http",
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8001)
    cli_args = parser.parse_args()

    mcp_app = create_reburn_mcp_server()
    if cli_args.transport == "stdio":
        mcp_app.run(transport="stdio")
    else:
        mcp_app.run(
            transport="streamable-http",
            host=cli_args.host,
            port=cli_args.port,
        )
