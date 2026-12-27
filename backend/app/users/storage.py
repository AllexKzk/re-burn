from sqlalchemy import (
    BigInteger,
    Column,
    DateTime,
    Float,
    Integer,
    MetaData,
    Table,
    Text,
    func,
    inspect,
    select,
    text,
)
from sqlalchemy.engine import Connection, Engine

from app.users.domain import INITIAL_USER_BALANCE, TelegramAuthPayload, UserRecord

_USERS_SCHEMA_LOCK_ID = 726385243

metadata = MetaData()

users = Table(
    "users",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("telegram_id", BigInteger, unique=True, nullable=False),
    Column("username", Text, nullable=True),
    Column("first_name", Text, nullable=False),
    Column("last_name", Text, nullable=True),
    Column("photo_url", Text, nullable=True),
    Column("balance", Float, nullable=False, server_default="20"),
    Column("auth_date", BigInteger, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
)


def initialize_users(connection: Connection) -> None:
    """Create the users table idempotently."""
    if connection.dialect.name == "postgresql":
        connection.execute(text("SELECT pg_advisory_xact_lock(:lock_id)"), {"lock_id": _USERS_SCHEMA_LOCK_ID})
    metadata.create_all(connection)
    columns = {column["name"] for column in inspect(connection).get_columns("users")}
    if "balance" not in columns:
        connection.execute(text("ALTER TABLE users ADD COLUMN balance FLOAT NOT NULL DEFAULT 20"))


def upsert_telegram_user(engine: Engine, payload: TelegramAuthPayload) -> UserRecord:
    """Insert or update a Telegram-authenticated user and return the stored record."""
    with engine.begin() as connection:
        initialize_users(connection)
        existing_id = connection.execute(
            select(users.c.id).where(users.c.telegram_id == payload.id)
        ).scalar_one_or_none()
        if existing_id is None:
            inserted = connection.execute(
                users.insert()
                .values(
                    telegram_id=payload.id,
                    username=payload.username,
                    first_name=payload.first_name,
                    last_name=payload.last_name,
                    photo_url=payload.photo_url,
                    balance=INITIAL_USER_BALANCE,
                    auth_date=payload.auth_date,
                )
                .returning(
                    users.c.id,
                    users.c.telegram_id,
                    users.c.username,
                    users.c.first_name,
                    users.c.last_name,
                    users.c.photo_url,
                    users.c.balance,
                )
            ).one()
            row = inserted
        else:
            row = connection.execute(
                users.update()
                .where(users.c.id == existing_id)
                .values(
                    username=payload.username,
                    first_name=payload.first_name,
                    last_name=payload.last_name,
                    photo_url=payload.photo_url,
                    auth_date=payload.auth_date,
                    updated_at=func.now(),
                )
                .returning(
                    users.c.id,
                    users.c.telegram_id,
                    users.c.username,
                    users.c.first_name,
                    users.c.last_name,
                    users.c.photo_url,
                    users.c.balance,
                )
            ).one()
    return UserRecord(
        id=int(row.id),
        telegram_id=int(row.telegram_id),
        username=row.username,
        first_name=str(row.first_name),
        last_name=row.last_name,
        photo_url=row.photo_url,
        balance=float(row.balance),
    )


def get_user_by_id(engine: Engine, user_id: int) -> UserRecord | None:
    """Fetch a user by internal primary key."""
    with engine.begin() as connection:
        initialize_users(connection)
        row = connection.execute(
            select(
                users.c.id,
                users.c.telegram_id,
                users.c.username,
                users.c.first_name,
                users.c.last_name,
                users.c.photo_url,
                users.c.balance,
            ).where(users.c.id == user_id)
        ).one_or_none()
    if row is None:
        return None
    return UserRecord(
        id=int(row.id),
        telegram_id=int(row.telegram_id),
        username=row.username,
        first_name=str(row.first_name),
        last_name=row.last_name,
        photo_url=row.photo_url,
        balance=float(row.balance),
    )


def deduct_user_balance(engine: Engine, user_id: int, amount: float) -> float:
    """Atomically deduct `amount` from user's balance, raising ValueError if insufficient."""
    with engine.begin() as connection:
        initialize_users(connection)
        current = connection.execute(
            select(users.c.balance).where(users.c.id == user_id).with_for_update()
        ).scalar_one_or_none()
        if current is None:
            raise ValueError("User not found")
        new_balance = float(current) - amount
        if new_balance < 0:
            raise ValueError("Insufficient balance")
        connection.execute(
            users.update()
            .where(users.c.id == user_id)
            .values(balance=new_balance, updated_at=func.now())
        )
    return new_balance
