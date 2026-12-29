import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.exc import SQLAlchemyError

from app.adapters.mcp import create_reburn_mcp_server
from app.cemetery.storage import (
    PlotRow,
    create_database,
    get_plot_price,
    read_grid,
    read_user_plots,
    update_grid,
)
from app.core.config import load_settings
from app.personas.onboarding_storage import get_all_onboarding_full_names
from app.personas.router import router as personas_router
from app.users.domain import UserRecord
from app.users.router import get_optional_current_user
from app.users.router import router as auth_router
from app.users.storage import deduct_user_balance


class PlotUpdate(BaseModel):
    x: int = Field(ge=0, le=4, strict=True)
    y: int = Field(ge=0, le=4, strict=True)
    price: float = Field(ge=1, strict=True, allow_inf_nan=False)


def _configure_app_logging() -> None:
    app_logger = logging.getLogger("app")
    if not app_logger.handlers and not logging.getLogger().handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(levelname)s:%(name)s:%(message)s"))
        app_logger.addHandler(handler)
    app_logger.setLevel(logging.INFO)


def create_app(database_url: str | None = None) -> FastAPI:
    _configure_app_logging()
    resolved_db_url = database_url or load_settings().database_url.get_secret_value()
    engine = create_database(resolved_db_url)
    mcp_server = create_reburn_mcp_server(cemetery_engine=engine)
    mcp_asgi_app = mcp_server.streamable_http_app(streamable_http_path="/mcp")

    @asynccontextmanager
    async def _lifespan(_app: FastAPI) -> AsyncIterator[None]:
        async with mcp_asgi_app.router.lifespan_context(mcp_asgi_app):
            yield

    app = FastAPI(lifespan=_lifespan)
    app.state.db_engine = engine
    app.include_router(auth_router)
    app.include_router(personas_router)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, error: RequestValidationError) -> JSONResponse:
        details = [{"loc": item["loc"], "msg": item["msg"], "type": item["type"]} for item in error.errors()]
        return JSONResponse(status_code=422, content={"detail": details})

    @app.get("/")
    def hello() -> dict[str, str]:
        return {"message": "Hello, world!"}

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    def _enrich_plots(plots: list[PlotRow]) -> list[dict[str, object]]:
        names = get_all_onboarding_full_names(engine)
        enriched: list[dict[str, object]] = []
        for row in plots:
            owner_full_name = (
                names.get(f"plot-{row['x']}-{row['y']}") if row["owner_user_id"] is not None else None
            )
            enriched.append({**row, "owner_full_name": owner_full_name})
        return enriched

    @app.get("/cemetery")
    def get_cemetery() -> dict[str, list[dict[str, object]]]:
        try:
            return {"plots": _enrich_plots(read_grid(engine))}
        except SQLAlchemyError as error:
            raise HTTPException(status_code=503, detail="Cemetery storage is unavailable") from error

    @app.get("/cemetery/my-plots")
    def get_my_plots(
        current_user: Annotated[UserRecord | None, Depends(get_optional_current_user)],
    ) -> dict[str, list[dict[str, object]]]:
        if current_user is None:
            raise HTTPException(status_code=401, detail="Not authenticated")
        try:
            return {"plots": _enrich_plots(read_user_plots(engine, current_user.id))}
        except SQLAlchemyError as error:
            raise HTTPException(status_code=503, detail="Cemetery storage is unavailable") from error

    @app.post("/cemetery/plots")
    def update_cemetery(
        request: PlotUpdate,
        current_user: Annotated[UserRecord | None, Depends(get_optional_current_user)],
    ) -> dict[str, object]:
        try:
            if current_user is not None:
                current_price = get_plot_price(engine, request.x, request.y)
                if current_price is not None and request.price < current_price:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Price must be at least current plot price (${current_price:.2f})",
                    )
                try:
                    new_balance = deduct_user_balance(engine, current_user.id, request.price)
                except ValueError as error:
                    raise HTTPException(status_code=400, detail=str(error)) from error
                plots = update_grid(
                    engine,
                    request.x,
                    request.y,
                    request.price,
                    owner_user_id=current_user.id,
                )
                return {"plots": _enrich_plots(plots), "balance": new_balance}
            return {"plots": _enrich_plots(update_grid(engine, request.x, request.y, request.price))}
        except SQLAlchemyError as error:
            raise HTTPException(status_code=503, detail="Cemetery storage is unavailable") from error
        except (ValueError, OverflowError) as error:
            raise HTTPException(status_code=422, detail="Cannot calculate grid prices") from error

    app.mount("/", mcp_asgi_app)
    return app


app = create_app()
