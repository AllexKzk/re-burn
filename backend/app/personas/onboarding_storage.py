import json
import secrets
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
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

_ONBOARDING_SCHEMA_LOCK_ID = 726385245

metadata = MetaData()

persona_onboarding = Table(
    "persona_onboarding",
    metadata,
    Column("persona_id", Text, primary_key=True),
    Column("owner_user_id", Integer, nullable=True),
    Column("full_name", Text, nullable=False),
    Column("birth_date_city", Text, nullable=True),
    Column("will_text", Text, nullable=True),
    Column("death_approvers_json", Text, nullable=True),
    Column("role_usernames_json", Text, nullable=True),
    Column("completed", Boolean, nullable=False, server_default="false"),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
)


class DeathApproverLink(BaseModel):
    """Personal confirmation link for one designated death-verification approver."""

    model_config = ConfigDict(frozen=True)

    label: str
    url: str


class RoleUsernames(BaseModel):
    """Telegram usernames assigned to each visibility circle."""

    model_config = ConfigDict(frozen=True)

    family: list[str] = Field(default_factory=list)
    friends: list[str] = Field(default_factory=list)
    colleagues: list[str] = Field(default_factory=list)


class PersonaOnboardingRecord(BaseModel):
    """Persisted onboarding profile collected by the Tomb Sales Manager chat."""

    model_config = ConfigDict(frozen=True)

    persona_id: str
    owner_user_id: int | None = None
    full_name: str
    birth_date_city: str | None = None
    has_will: bool = False
    death_approver_count: int = 0
    role_usernames: RoleUsernames = Field(default_factory=RoleUsernames)
    completed: bool = False


def initialize_onboarding(connection: Connection) -> None:
    """Create and migrate the persona_onboarding table idempotently."""
    if connection.dialect.name == "postgresql":
        connection.execute(text("SELECT pg_advisory_xact_lock(:lock_id)"), {"lock_id": _ONBOARDING_SCHEMA_LOCK_ID})
    metadata.create_all(connection)
    existing_cols = {col["name"] for col in inspect(connection).get_columns("persona_onboarding")}
    if "will_text" not in existing_cols:
        connection.execute(text("ALTER TABLE persona_onboarding ADD COLUMN will_text TEXT NULL"))
    if "death_approvers_json" not in existing_cols:
        connection.execute(text("ALTER TABLE persona_onboarding ADD COLUMN death_approvers_json TEXT NULL"))
    if "role_usernames_json" not in existing_cols:
        connection.execute(text("ALTER TABLE persona_onboarding ADD COLUMN role_usernames_json TEXT NULL"))


def _parse_role_usernames(raw: str | None) -> RoleUsernames:
    if not raw:
        return RoleUsernames()
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            return RoleUsernames.model_validate(parsed)
    except (ValueError, TypeError):
        pass
    return RoleUsernames()


def _count_approvers(raw: str | None) -> int:
    if not raw:
        return 0
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return len(parsed)
    except (ValueError, TypeError):
        pass
    return 0


def _row_to_record(row: Any) -> PersonaOnboardingRecord:
    return PersonaOnboardingRecord(
        persona_id=str(row.persona_id),
        owner_user_id=int(row.owner_user_id) if row.owner_user_id is not None else None,
        full_name=str(row.full_name),
        birth_date_city=str(row.birth_date_city) if row.birth_date_city is not None else None,
        has_will=bool(row.will_text),
        death_approver_count=_count_approvers(row.death_approvers_json),
        role_usernames=_parse_role_usernames(row.role_usernames_json),
        completed=bool(row.completed),
    )


def get_all_onboarding_full_names(engine: Engine) -> dict[str, str]:
    """Return mapping of persona_id -> full_name for all onboarded plots."""
    with engine.begin() as connection:
        initialize_onboarding(connection)
        rows = connection.execute(
            select(persona_onboarding.c.persona_id, persona_onboarding.c.full_name)
        ).all()
    return {str(row.persona_id): str(row.full_name) for row in rows}


def get_persona_onboarding(engine: Engine, persona_id: str) -> PersonaOnboardingRecord | None:
    """Fetch onboarding details for a persona, or None if not yet started."""
    with engine.begin() as connection:
        initialize_onboarding(connection)
        row = connection.execute(
            select(
                persona_onboarding.c.persona_id,
                persona_onboarding.c.owner_user_id,
                persona_onboarding.c.full_name,
                persona_onboarding.c.birth_date_city,
                persona_onboarding.c.will_text,
                persona_onboarding.c.death_approvers_json,
                persona_onboarding.c.role_usernames_json,
                persona_onboarding.c.completed,
            ).where(persona_onboarding.c.persona_id == persona_id)
        ).one_or_none()
    if row is None:
        return None
    return _row_to_record(row)


def upsert_persona_onboarding(
    engine: Engine,
    persona_id: str,
    *,
    owner_user_id: int | None,
    full_name: str,
    birth_date_city: str | None,
    completed: bool,
    will_text: str | None = None,
    role_usernames: RoleUsernames | None = None,
) -> PersonaOnboardingRecord:
    """Insert or update onboarding details for a persona without erasing omitted sealed fields."""
    with engine.begin() as connection:
        initialize_onboarding(connection)
        existing = connection.execute(
            select(
                persona_onboarding.c.persona_id,
                persona_onboarding.c.will_text,
                persona_onboarding.c.role_usernames_json,
            ).where(persona_onboarding.c.persona_id == persona_id)
        ).one_or_none()

        returning_cols = (
            persona_onboarding.c.persona_id,
            persona_onboarding.c.owner_user_id,
            persona_onboarding.c.full_name,
            persona_onboarding.c.birth_date_city,
            persona_onboarding.c.will_text,
            persona_onboarding.c.death_approvers_json,
            persona_onboarding.c.role_usernames_json,
            persona_onboarding.c.completed,
        )

        if existing is None:
            row = connection.execute(
                persona_onboarding.insert()
                .values(
                    persona_id=persona_id,
                    owner_user_id=owner_user_id,
                    full_name=full_name,
                    birth_date_city=birth_date_city,
                    will_text=will_text,
                    role_usernames_json=role_usernames.model_dump_json() if role_usernames is not None else None,
                    completed=completed,
                )
                .returning(*returning_cols)
            ).one()
        else:
            next_will = will_text if will_text is not None else existing.will_text
            next_roles = (
                role_usernames.model_dump_json() if role_usernames is not None else existing.role_usernames_json
            )
            row = connection.execute(
                persona_onboarding.update()
                .where(persona_onboarding.c.persona_id == persona_id)
                .values(
                    owner_user_id=owner_user_id,
                    full_name=full_name,
                    birth_date_city=birth_date_city,
                    will_text=next_will,
                    role_usernames_json=next_roles,
                    completed=completed,
                    updated_at=func.now(),
                )
                .returning(*returning_cols)
            ).one()
    return _row_to_record(row)


def generate_death_approver_links(
    engine: Engine,
    persona_id: str,
    labels: list[str],
    *,
    base_url: str = "",
) -> list[DeathApproverLink]:
    """Generate up to 3 personal death-confirmation links and store their tokens."""
    bounded = [label.strip()[:80] or f"Доверенное лицо {idx + 1}" for idx, label in enumerate(labels[:3])]
    stored: list[dict[str, str]] = []
    links: list[DeathApproverLink] = []
    cleaned_base = base_url.rstrip("/")

    for label in bounded:
        token = secrets.token_urlsafe(18)
        url = f"{cleaned_base}/death-confirm/{persona_id}?token={token}"
        stored.append({"label": label, "token": token})
        links.append(DeathApproverLink(label=label, url=url))

    with engine.begin() as connection:
        initialize_onboarding(connection)
        connection.execute(
            persona_onboarding.update()
            .where(persona_onboarding.c.persona_id == persona_id)
            .values(death_approvers_json=json.dumps(stored, ensure_ascii=False), updated_at=func.now())
        )
    return links
