from sqlalchemy import (
    Column,
    Float,
    ForeignKey,
    Integer,
    MetaData,
    Table,
    bindparam,
    create_engine,
    inspect,
    select,
    text,
    update,
)
from sqlalchemy.engine import Connection, Engine
from typing_extensions import TypedDict

from app.cemetery.valuation import Anchor, value_plot

metadata = MetaData()
cemetery = Table(
    "cemeteries", metadata, Column("id", Integer, primary_key=True),
    Column("grid_size", Integer, nullable=False, server_default="5"),
)
plot = Table(
    "plots",
    metadata,
    Column("cemetery_id", ForeignKey("cemeteries.id"), primary_key=True),
    Column("x", Integer, primary_key=True),
    Column("y", Integer, primary_key=True),
    Column("price", Float, nullable=False),
    Column("entered_price", Float, nullable=False, server_default="1"),
    Column("owner_user_id", Integer, nullable=True),
)


def create_database(url: str) -> Engine:
    return create_engine(url)


def initialize(connection: Connection) -> None:
    if connection.dialect.name == "postgresql":
        # Serialize PostgreSQL's check-then-create schema initialization.
        connection.execute(text("SELECT pg_advisory_xact_lock(726385241)"))
    metadata.create_all(connection)
    cemetery_columns = {column["name"] for column in inspect(connection).get_columns("cemeteries")}
    if "grid_size" not in cemetery_columns:
        connection.execute(text("ALTER TABLE cemeteries ADD COLUMN grid_size INTEGER NOT NULL DEFAULT 10"))
    columns = {column["name"] for column in inspect(connection).get_columns("plots")}
    if "entered_price" not in columns:
        connection.execute(text("ALTER TABLE plots ADD COLUMN entered_price FLOAT NOT NULL DEFAULT 1"))
    if "owner_user_id" not in columns:
        connection.execute(text("ALTER TABLE plots ADD COLUMN owner_user_id INTEGER NULL"))
    connection.execute(text("INSERT INTO cemeteries (id, grid_size) VALUES (1, 5) ON CONFLICT DO NOTHING"))
    connection.execute(
        text(
            "INSERT INTO plots (cemetery_id, x, y, price) "
            "VALUES (1, :x, :y, 1) ON CONFLICT DO NOTHING"
        ),
        [{"x": x, "y": y} for y in range(5) for x in range(5)],
    )
    if connection.execute(select(cemetery.c.grid_size).where(cemetery.c.id == 1)).scalar_one() != 5:
        recalculate(connection)
        connection.execute(update(cemetery).where(cemetery.c.id == 1).values(grid_size=5))


class PlotRow(TypedDict):
    x: int
    y: int
    price: float
    owner_user_id: int | None


def grid_rows(connection: Connection) -> list[PlotRow]:
    rows = connection.execute(select(plot.c.x, plot.c.y, plot.c.price, plot.c.owner_user_id).where(
        plot.c.cemetery_id == 1, plot.c.x < 5, plot.c.y < 5
    ).order_by(plot.c.y, plot.c.x))
    return [
        {
            "x": int(row.x),
            "y": int(row.y),
            "price": float(row.price),
            "owner_user_id": int(row.owner_user_id) if row.owner_user_id is not None else None,
        }
        for row in rows
    ]


def read_grid(engine: Engine) -> list[PlotRow]:
    with engine.begin() as connection:
        initialize(connection)
        return grid_rows(connection)


def read_user_plots(engine: Engine, user_id: int) -> list[PlotRow]:
    """Return plots owned by `user_id` ordered by (y, x)."""
    with engine.begin() as connection:
        initialize(connection)
        rows = connection.execute(
            select(plot.c.x, plot.c.y, plot.c.price, plot.c.owner_user_id)
            .where(plot.c.cemetery_id == 1, plot.c.owner_user_id == user_id)
            .order_by(plot.c.y, plot.c.x)
        )
    return [
        {
            "x": int(row.x),
            "y": int(row.y),
            "price": float(row.price),
            "owner_user_id": int(row.owner_user_id) if row.owner_user_id is not None else None,
        }
        for row in rows
    ]


def get_plot_price(engine: Engine, x: int, y: int) -> float | None:
    """Return current price for plot (x, y), or None if not found."""
    with engine.begin() as connection:
        initialize(connection)
        row = connection.execute(
            select(plot.c.price).where(plot.c.cemetery_id == 1, plot.c.x == x, plot.c.y == y)
        ).scalar_one_or_none()
    return float(row) if row is not None else None


def update_grid(
    engine: Engine,
    x: int,
    y: int,
    price: float,
    *,
    owner_user_id: int | None = None,
) -> list[PlotRow]:
    with engine.begin() as connection:
        initialize(connection)
        connection.execute(select(cemetery.c.id).where(cemetery.c.id == 1).with_for_update())
        values: dict[str, object] = {"entered_price": price}
        if owner_user_id is not None:
            values["owner_user_id"] = owner_user_id
        connection.execute(
            update(plot).where(plot.c.cemetery_id == 1, plot.c.x == x, plot.c.y == y)
            .values(**values)
        )
        recalculate(connection)
        return grid_rows(connection)


def recalculate(connection: Connection) -> None:
    rows = connection.execute(
        select(plot.c.x, plot.c.y, plot.c.entered_price).where(
            plot.c.cemetery_id == 1, plot.c.x < 5, plot.c.y < 5
        )
    ).all()
    if not rows:
        return
    anchors = [Anchor((row.x, row.y), row.entered_price - 1, 1) for row in rows]
    updates = [
        {
            "b_x": row.x,
            "b_y": row.y,
            "price": value_plot((row.x, row.y), 1, anchors).total,
        }
        for row in rows
    ]
    connection.execute(
        update(plot)
        .where(
            plot.c.cemetery_id == 1,
            plot.c.x == bindparam("b_x"),
            plot.c.y == bindparam("b_y"),
        )
        .values(price=bindparam("price")),
        updates,
    )
