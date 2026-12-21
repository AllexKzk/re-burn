import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.exc import SQLAlchemyError

from app.adapters.mcp import create_reburn_mcp_server
from app.cemetery.storage import create_database, read_grid, update_grid
from app.core.config import load_settings
from app.personas.router import router as personas_router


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

    @app.get("/cemetery")
    def get_cemetery() -> dict[str, list[dict[str, int | float]]]:
        try:
            return {"plots": read_grid(engine)}
        except SQLAlchemyError as error:
            raise HTTPException(status_code=503, detail="Cemetery storage is unavailable") from error

    @app.post("/cemetery/plots")
    def update_cemetery(request: PlotUpdate) -> dict[str, list[dict[str, int | float]]]:
        try:
            return {"plots": update_grid(engine, request.x, request.y, request.price)}
        except SQLAlchemyError as error:
            raise HTTPException(status_code=503, detail="Cemetery storage is unavailable") from error
        except (ValueError, OverflowError) as error:
            raise HTTPException(status_code=422, detail="Cannot calculate grid prices") from error

    app.mount("/", mcp_asgi_app)
    return app


app = create_app()
