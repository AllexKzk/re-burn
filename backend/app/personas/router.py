import hashlib
import json
from collections.abc import AsyncIterator, Sequence
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    TypeAdapter,
    ValidationError,
    field_validator,
)
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.adapters.guardrails import (
    PromptInjectionDetectedError,
    before_log,
    validate_user_input,
)
from app.adapters.llm.client import (
    LLMClientError,
    LLMTransientError,
    OpenAICompatibleEmbeddingAdapter,
    OpenAICompatibleLLMClient,
)
from app.adapters.llm.personas import (
    OpenAICompatiblePersonaChatAdapter,
    OpenAICompatiblePersonaExtractorAdapter,
)
from app.adapters.observability import (
    CompositeSpanSink,
    InstrumentedRetrieverAdapter,
    JsonlSpanSink,
    LangfuseSpanSink,
    NullSpanSink,
    SpanSink,
    Tracer,
)
from app.adapters.resilience import build_degraded_rag_reply
from app.cemetery.storage import create_database
from app.core.config import load_settings
from app.personas.application import (
    MAX_PROFILE_BOUNDARIES,
    MAX_PROFILE_NOTES,
    EmbeddingPort,
    PersonaArchiveIndexer,
    PersonaChatPort,
    PersonaProfile,
    PersonaStructuredOutputError,
    PersonaToolDispatcher,
)
from app.personas.domain import (
    MAX_CHAT_QUERY_CHARS,
    MAX_TELEGRAM_RAW_MESSAGES,
    PersonaChatQuery,
    PersonaId,
    RetrievedFact,
    VisibilityCircle,
    parse_telegram_export,
    redact_archive_messages,
    select_style_sample,
)
from app.personas.infrastructure import (
    FakePersonaChatAdapter,
    FakePersonaMemoryAdapter,
    FakePersonaReactionsAdapter,
)
from app.personas.onboarding_storage import (
    RoleUsernames,
    generate_death_approver_links,
    get_persona_onboarding,
    upsert_persona_onboarding,
)
from app.personas.postgres_rag import (
    DEFAULT_EMBEDDING_DIM,
    PostgresHybridRetrieverAdapter,
    PostgresPersonaMemoryAdapter,
)
from app.users.domain import UserRecord
from app.users.router import get_optional_current_user

router = APIRouter(prefix="/personas", tags=["personas"])

_PERSONA_ID_ADAPTER = TypeAdapter(PersonaId)
_MAX_ARCHIVE_UPLOAD_BYTES = 50 * 1024 * 1024

_DEFAULT_PROFILE = PersonaProfile(
    tone="warm",
    vocabulary_notes=["grounded conversational tone"],
    boundaries=["Stay grounded in retrieved facts"],
)


def _default_visibilities() -> list[VisibilityCircle]:
    return ["public"]


class ChatHistoryTurn(BaseModel):
    """Single prior conversation turn for multi-turn persona chat."""

    model_config = ConfigDict(extra="forbid", strict=True)

    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=MAX_CHAT_QUERY_CHARS)


class PersonaChatStreamRequest(BaseModel):
    """Request body for streaming persona chat."""

    model_config = ConfigDict(extra="forbid", strict=True)

    user_message: str = Field(min_length=1, max_length=MAX_CHAT_QUERY_CHARS)
    allowed_visibilities: list[VisibilityCircle] = Field(default_factory=_default_visibilities, min_length=1)
    history: list[ChatHistoryTurn] = Field(default_factory=list, max_length=12)


def _validate_persona_id(persona_id: str) -> str:
    try:
        return _PERSONA_ID_ADAPTER.validate_python(persona_id)
    except ValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=[{"loc": list(err["loc"]), "msg": err["msg"], "type": err["type"]} for err in exc.errors()],
        ) from exc


def get_persona_retriever(request: Request) -> PostgresHybridRetrieverAdapter:
    """Resolve PostgresHybridRetrieverAdapter backed by the app database engine."""
    engine: Engine = request.app.state.db_engine
    return PostgresHybridRetrieverAdapter(engine, embedding_dim=DEFAULT_EMBEDDING_DIM)


@lru_cache(maxsize=4)
def _get_cached_langfuse_sink(public_key: str, secret_key: str, host: str) -> LangfuseSpanSink:
    return LangfuseSpanSink(public_key=public_key, secret_key=secret_key, host=host)


def get_tracer() -> Tracer:
    """Resolve fail-safe Tracer configured from application settings."""
    settings = load_settings()
    sinks: list[SpanSink] = []
    if settings.trace_file_path:
        sinks.append(JsonlSpanSink(settings.trace_file_path))
    if settings.langfuse_public_key is not None and settings.langfuse_secret_key is not None:
        sinks.append(
            _get_cached_langfuse_sink(
                settings.langfuse_public_key.get_secret_value(),
                settings.langfuse_secret_key.get_secret_value(),
                settings.langfuse_host,
            )
        )
    sink: SpanSink = (
        sinks[0]
        if len(sinks) == 1
        else CompositeSpanSink(sinks)
        if len(sinks) > 1
        else NullSpanSink()
    )
    return Tracer(
        sink=sink,
        app_version=settings.app_version,
        trace_content_enabled=settings.trace_content_enabled,
        content_sanitizer=before_log,
    )


def get_persona_embedder() -> EmbeddingPort | None:
    """Resolve OpenAICompatibleEmbeddingAdapter when LLM_API_KEY is configured."""
    settings = load_settings()
    if settings.llm_api_key is None:
        return None
    return OpenAICompatibleEmbeddingAdapter(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        dimensions=DEFAULT_EMBEDDING_DIM,
        timeout_seconds=settings.llm_timeout_seconds,
    )


def get_persona_chat_port() -> PersonaChatPort:
    """Resolve the PersonaChatPort implementation from application settings and Postgres RAG."""
    settings = load_settings()
    if settings.llm_api_key is None:
        return FakePersonaChatAdapter()
    client = OpenAICompatibleLLMClient(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        timeout_seconds=settings.llm_timeout_seconds,
        max_tokens=2048,
    )
    embedder = get_persona_embedder()
    if embedder is not None:
        retriever = PostgresHybridRetrieverAdapter(
            create_database(settings.database_url.get_secret_value()),
            embedding_dim=DEFAULT_EMBEDDING_DIM,
        )
        memory_port: Any = PostgresPersonaMemoryAdapter(retriever, embedder)
    else:
        memory_port = FakePersonaMemoryAdapter()
    dispatcher = PersonaToolDispatcher(
        memory_port=memory_port,
        reactions_port=FakePersonaReactionsAdapter(),
    )
    return OpenAICompatiblePersonaChatAdapter(client, tool_dispatcher=dispatcher)


def _format_sse(payload: dict[str, Any]) -> str:
    """Serialize a structured event payload as a single SSE data frame."""
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


def _chunk_text(text: str, chunk_size: int = 24) -> list[str]:
    """Split reply text into deterministic non-empty chunks for SSE token streaming."""
    return [text[i : i + chunk_size] for i in range(0, len(text), chunk_size)] or [text]


def _sanitize_error_detail(exc: Exception) -> str:
    """Return a generic client-safe error detail without exposing exception internals."""
    return "Chat streaming failed"


class PersonaOnboardingRequest(BaseModel):
    """Request body for saving scripted Tomb Sales Manager onboarding details."""

    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=1, max_length=200)
    birth_date_city: str | None = Field(default=None, max_length=200)
    will_text: str | None = Field(default=None, max_length=10_000)
    role_usernames: RoleUsernames | None = None
    completed: bool = False

    @field_validator("full_name")
    @classmethod
    def _validate_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("full_name must not be blank")
        return cleaned

    @field_validator("birth_date_city")
    @classmethod
    def _clean_birth_date_city(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("will_text")
    @classmethod
    def _clean_will_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class DeathApproversRequest(BaseModel):
    """Request body for generating personal death-confirmation links (max 3)."""

    model_config = ConfigDict(extra="forbid")

    labels: list[str] = Field(min_length=1, max_length=3)


@router.get("/{persona_id}/onboarding")
def read_persona_onboarding(
    persona_id: str,
    request: Request,
) -> dict[str, Any]:
    """Return saved Tomb Sales Manager onboarding state for a persona."""
    validated_id = _validate_persona_id(persona_id)
    engine: Engine = request.app.state.db_engine
    try:
        record = get_persona_onboarding(engine, validated_id)
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Onboarding storage is unavailable") from exc
    return {
        "persona_id": validated_id,
        "onboarding": record.model_dump() if record is not None else None,
    }


@router.post("/{persona_id}/onboarding")
def save_persona_onboarding(
    persona_id: str,
    payload: PersonaOnboardingRequest,
    request: Request,
    current_user: Annotated[UserRecord | None, Depends(get_optional_current_user)],
) -> dict[str, Any]:
    """Save or update scripted Tomb Sales Manager onboarding details for a persona."""
    validated_id = _validate_persona_id(persona_id)
    engine: Engine = request.app.state.db_engine
    try:
        record = upsert_persona_onboarding(
            engine,
            validated_id,
            owner_user_id=current_user.id if current_user is not None else None,
            full_name=payload.full_name,
            birth_date_city=payload.birth_date_city,
            will_text=payload.will_text,
            role_usernames=payload.role_usernames,
            completed=payload.completed,
        )
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Onboarding storage is unavailable") from exc
    return {
        "persona_id": validated_id,
        "onboarding": record.model_dump(),
    }


@router.post("/{persona_id}/onboarding/approvers")
def create_death_approver_links(
    persona_id: str,
    payload: DeathApproversRequest,
    request: Request,
) -> dict[str, Any]:
    """Generate up to 3 personal death-confirmation links for trusted approvers."""
    validated_id = _validate_persona_id(persona_id)
    engine: Engine = request.app.state.db_engine
    base_url = str(request.base_url).rstrip("/")
    try:
        links = generate_death_approver_links(
            engine,
            validated_id,
            payload.labels,
            base_url=base_url,
        )
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Onboarding storage is unavailable") from exc
    return {
        "persona_id": validated_id,
        "links": [link.model_dump() for link in links],
    }


@router.get("/{persona_id}")
async def get_persona_status(
    persona_id: str,
    retriever: Annotated[PostgresHybridRetrieverAdapter, Depends(get_persona_retriever)],
) -> dict[str, Any]:
    """Return indexing status, chunk count, visibilities, and profile for a persona."""
    validated_id = _validate_persona_id(persona_id)
    try:
        profile, chunk_count, visibilities = await retriever.get_persona_status(validated_id)
    except (SQLAlchemyError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail="Persona storage is unavailable") from exc
    return {
        "persona_id": validated_id,
        "indexed": chunk_count > 0,
        "chunk_count": chunk_count,
        "visibilities": visibilities,
        "profile": profile.model_dump() if profile is not None else None,
    }


@router.get("/{persona_id}/chunks/{fact_id}")
async def get_persona_chunk(
    persona_id: str,
    fact_id: str,
    retriever: Annotated[PostgresHybridRetrieverAdapter, Depends(get_persona_retriever)],
) -> dict[str, str]:
    """Return stored text and visibility for a single cited chunk."""
    validated_id = _validate_persona_id(persona_id)
    cleaned_fact_id = fact_id.strip()
    if not cleaned_fact_id or len(cleaned_fact_id) > 128:
        raise HTTPException(status_code=422, detail="Invalid fact_id")
    try:
        chunk = await retriever.get_fact_chunk(validated_id, cleaned_fact_id)
    except (SQLAlchemyError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail="Persona storage is unavailable") from exc
    if chunk is None:
        raise HTTPException(status_code=404, detail="Chunk not found")
    return {"persona_id": validated_id, **chunk}


def _detect_author_speaker(
    payload: dict[str, Any],
    current_user: UserRecord | None,
) -> str | None:
    """Identify the persona author's display name from Telegram `from_id` matching `telegram_id`."""
    if current_user is None:
        return None
    target_from_id = f"user{current_user.telegram_id}"
    raw_messages = payload.get("messages")
    if isinstance(raw_messages, list):
        for entry in raw_messages:
            if not isinstance(entry, dict):
                continue
            if str(entry.get("from_id") or "") == target_from_id:
                name = str(entry.get("from") or "").strip()
                if name:
                    return name
    return current_user.first_name


@router.post("/{persona_id}/archive")
async def ingest_persona_archive(
    persona_id: str,
    retriever: Annotated[PostgresHybridRetrieverAdapter, Depends(get_persona_retriever)],
    current_user: Annotated[UserRecord | None, Depends(get_optional_current_user)],
    file: Annotated[UploadFile, File()],
    visibility: Annotated[VisibilityCircle, Form()] = "public",
    append: Annotated[bool, Form()] = False,
    partner_name: Annotated[str | None, Form()] = None,
    partner_status: Annotated[str | None, Form()] = None,
) -> dict[str, Any]:
    """Ingest a Telegram Desktop result.json export, extract profile, and index into Postgres."""
    validated_id = _validate_persona_id(persona_id)
    settings = load_settings()
    if settings.llm_api_key is None:
        raise HTTPException(status_code=503, detail="LLM_API_KEY is not configured")

    raw_bytes = await file.read(_MAX_ARCHIVE_UPLOAD_BYTES + 1)
    if len(raw_bytes) > _MAX_ARCHIVE_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Archive file exceeds 50 MB limit")

    try:
        payload = json.loads(raw_bytes.decode("utf-8"))
        if not isinstance(payload, dict):
            raise TypeError("Archive JSON root must be an object")
        raw_messages = payload.get("messages")
        if isinstance(raw_messages, list) and len(raw_messages) > MAX_TELEGRAM_RAW_MESSAGES:
            payload = {**payload, "messages": raw_messages[-MAX_TELEGRAM_RAW_MESSAGES:]}
        archive = parse_telegram_export(payload, persona_id=validated_id, visibility=visibility)
    except (UnicodeDecodeError, json.JSONDecodeError, ValidationError, ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=f"Invalid Telegram export JSON: {exc}") from exc

    embedder = OpenAICompatibleEmbeddingAdapter(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        dimensions=DEFAULT_EMBEDDING_DIM,
        timeout_seconds=settings.llm_timeout_seconds,
    )
    client = OpenAICompatibleLLMClient(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        timeout_seconds=settings.llm_timeout_seconds,
        max_tokens=2048,
    )
    extractor = OpenAICompatiblePersonaExtractorAdapter(client)

    try:
        redacted = redact_archive_messages(archive)
        author_name = _detect_author_speaker(payload, current_user)
        style_sample = select_style_sample(redacted, author_speaker=author_name)
        profile = await extractor.extract_profile(style_sample) if style_sample else _DEFAULT_PROFILE
        if author_name:
            author_boundary = (
                f"You are {author_name}; other speakers in the archive are people from your past, not the current user."
            )
            boundaries = [
                author_boundary,
                *[b for b in profile.boundaries if not b.startswith("You are ")][:9],
            ]
            profile = profile.model_copy(update={"boundaries": boundaries})
        cleaned_partner = partner_name.strip() if partner_name else ""
        cleaned_status = partner_status.strip() if partner_status else ""
        if cleaned_partner:
            partner_note = (
                f"Собеседник из архива ({visibility}): {cleaned_partner} — {cleaned_status}"
                if cleaned_status
                else f"Собеседник из архива ({visibility}): {cleaned_partner}"
            )[:200]
            updated_boundaries = list(dict.fromkeys([*profile.boundaries, partner_note]))[:MAX_PROFILE_BOUNDARIES]
            profile = profile.model_copy(update={"boundaries": updated_boundaries})
        if append:
            existing_profile, _, _ = await retriever.get_persona_status(validated_id)
            if existing_profile is not None:
                merged_notes = list(dict.fromkeys([*existing_profile.vocabulary_notes, *profile.vocabulary_notes]))[
                    :MAX_PROFILE_NOTES
                ]
                merged_boundaries = list(dict.fromkeys([*existing_profile.boundaries, *profile.boundaries]))[
                    :MAX_PROFILE_BOUNDARIES
                ]
                profile = existing_profile.model_copy(
                    update={"vocabulary_notes": merged_notes, "boundaries": merged_boundaries}
                )
        fact_id_prefix = f"c{hashlib.sha256(raw_bytes).hexdigest()[:8]}" if append else ""
        indexer = PersonaArchiveIndexer(embedder=embedder, retriever=retriever)
        report = await indexer.index_archive(archive, append=append, fact_id_prefix=fact_id_prefix)
        await retriever.save_profile(
            validated_id,
            profile,
            owner_user_id=current_user.id if current_user is not None else None,
        )
        _, total_chunks, _ = await retriever.get_persona_status(validated_id)
    except (LLMClientError, PersonaStructuredOutputError) as exc:
        raise HTTPException(status_code=502, detail=f"LLM processing failed: {exc}") from exc
    except (SQLAlchemyError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail="Persona storage is unavailable") from exc

    return {
        "persona_id": validated_id,
        "visibility": visibility,
        "profile": profile.model_dump(),
        "total_chunks": total_chunks,
        "indexed_chunks": report.indexed_chunks,
        "skipped_unchanged": report.skipped_unchanged,
        "deleted_stale": report.deleted_stale,
    }


@router.delete("/{persona_id}/archive")
async def clear_persona_archive(
    persona_id: str,
    retriever: Annotated[PostgresHybridRetrieverAdapter, Depends(get_persona_retriever)],
) -> dict[str, Any]:
    """Clear all indexed chunks and profile for a persona."""
    validated_id = _validate_persona_id(persona_id)
    try:
        deleted = await retriever.clear_persona(validated_id)
    except (SQLAlchemyError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail="Persona storage is unavailable") from exc
    return {"persona_id": validated_id, "deleted_chunks": deleted}


@router.get("/{persona_id}/chat/messages")
async def list_persona_chat_messages(
    persona_id: str,
    retriever: Annotated[PostgresHybridRetrieverAdapter, Depends(get_persona_retriever)],
) -> dict[str, Any]:
    """Return persisted conversation history for a persona."""
    validated_id = _validate_persona_id(persona_id)
    try:
        messages = await retriever.list_chat_messages(validated_id)
    except (SQLAlchemyError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail="Persona storage is unavailable") from exc
    return {"persona_id": validated_id, "messages": messages}


class JudgeLabelRequest(BaseModel):
    """Request body for saving a human PASS/FAIL label for judge calibration."""

    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=1, max_length=MAX_CHAT_QUERY_CHARS)
    answer: str = Field(min_length=1, max_length=4_000)
    cited_fact_ids: list[str] = Field(default_factory=list)
    expected_abstain: bool = False
    human_verdict: Literal["PASS", "FAIL"]
    notes: str = Field(default="", max_length=500)


def _resolve_local_calibration_path() -> Path:
    resolved = Path(__file__).resolve()
    for parent in (resolved.parents[2], resolved.parents[3]):
        candidate = parent / "evals"
        if candidate.is_dir():
            return candidate / "datasets" / "judge_calibration.local.jsonl"
    return resolved.parents[2] / "evals" / "datasets" / "judge_calibration.local.jsonl"


def _load_raw_json_objects(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    raw = path.read_text(encoding="utf-8")
    decoder = json.JSONDecoder()
    items: list[dict[str, Any]] = []
    idx = 0
    while idx < len(raw):
        while idx < len(raw) and raw[idx].isspace():
            idx += 1
        if idx >= len(raw):
            break
        obj, idx = decoder.raw_decode(raw, idx)
        if isinstance(obj, dict):
            items.append(obj)
    return items


@router.delete("/{persona_id}/chat/messages")
async def clear_persona_chat_messages(
    persona_id: str,
    retriever: Annotated[PostgresHybridRetrieverAdapter, Depends(get_persona_retriever)],
) -> dict[str, Any]:
    """Delete persisted conversation history for a persona."""
    validated_id = _validate_persona_id(persona_id)
    try:
        deleted = await retriever.clear_chat_messages(validated_id)
    except (SQLAlchemyError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail="Persona storage is unavailable") from exc
    return {"persona_id": validated_id, "deleted_messages": deleted}


@router.post("/{persona_id}/chat/messages/{message_id}/judge-label")
async def save_chat_judge_label(
    persona_id: str,
    message_id: int,
    body: JudgeLabelRequest,
    retriever: Annotated[PostgresHybridRetrieverAdapter, Depends(get_persona_retriever)],
) -> dict[str, Any]:
    """Save or update a human PASS/FAIL calibration sample from UI chat."""
    validated_id = _validate_persona_id(persona_id)
    try:
        retrieved_context = await retriever.get_fact_contents(validated_id, body.cited_fact_ids)
    except (SQLAlchemyError, RuntimeError):
        retrieved_context = []

    sample_id = f"ui-{validated_id}-{message_id}"
    sample = {
        "id": sample_id,
        "query": body.query,
        "retrieved_context": retrieved_context,
        "answer": body.answer,
        "key_facts": [],
        "expected_abstain": body.expected_abstain,
        "human_verdict": body.human_verdict,
        "notes": body.notes.strip(),
    }

    target_path = _resolve_local_calibration_path()
    target_path.parent.mkdir(parents=True, exist_ok=True)
    existing = _load_raw_json_objects(target_path)
    updated = [item for item in existing if item.get("id") != sample_id]
    updated.append(sample)
    target_path.write_text(
        "\n\n".join(json.dumps(item, ensure_ascii=False, indent=2) for item in updated) + "\n",
        encoding="utf-8",
    )
    return {"saved": True, "sample": sample, "total_samples": len(updated)}


def _merge_onboarding_into_profile(
    profile: PersonaProfile,
    engine: Engine,
    persona_id: str,
) -> PersonaProfile:
    """Include Tomb Sales Manager onboarding details in persona boundaries for chat prompts."""
    try:
        onboarding = get_persona_onboarding(engine, persona_id)
    except SQLAlchemyError:
        return profile
    if onboarding is None:
        return profile

    onboarding_notes: list[str] = [f"Полное имя (ФИО): {onboarding.full_name}"[:200]]
    if onboarding.birth_date_city:
        onboarding_notes.append(f"Дата и город рождения: {onboarding.birth_date_city}"[:200])

    merged_boundaries = list(dict.fromkeys([*onboarding_notes, *profile.boundaries]))[:MAX_PROFILE_BOUNDARIES]
    return profile.model_copy(update={"boundaries": merged_boundaries})


@router.post("/{persona_id}/chat/stream")
async def stream_persona_chat(
    persona_id: str,
    body: PersonaChatStreamRequest,
    request: Request,
    chat_port: Annotated[PersonaChatPort, Depends(get_persona_chat_port)],
    retriever: Annotated[PostgresHybridRetrieverAdapter, Depends(get_persona_retriever)],
    embedder: Annotated[EmbeddingPort | None, Depends(get_persona_embedder)],
    current_user: Annotated[UserRecord | None, Depends(get_optional_current_user)],
    tracer: Annotated[Tracer, Depends(get_tracer)],
) -> StreamingResponse:
    """Stream persona chat status, tool_call, delta, and completion events as SSE."""
    try:
        query = PersonaChatQuery(persona_id=persona_id, user_message=body.user_message)
        sanitized_message = validate_user_input(query.user_message)
        query = query.model_copy(update={"user_message": sanitized_message})
    except PromptInjectionDetectedError as exc:
        raise HTTPException(status_code=400, detail="Unsafe prompt input rejected") from exc
    except ValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=[{"loc": list(err["loc"]), "msg": err["msg"], "type": err["type"]} for err in exc.errors()],
        ) from exc

    async def _persist_turn(
        role: str,
        content: str,
        *,
        cited_fact_ids: Sequence[str] = (),
        tool_calls_made: Sequence[str] = (),
        insufficient_evidence: bool = False,
    ) -> None:
        try:
            await retriever.append_chat_message(
                query.persona_id,
                role,
                content,
                user_id=current_user.id if current_user is not None else None,
                cited_fact_ids=cited_fact_ids,
                tool_calls_made=tool_calls_made,
                insufficient_evidence=insufficient_evidence,
            )
        except (SQLAlchemyError, RuntimeError, AttributeError):
            pass

    async def event_generator() -> AsyncIterator[str]:
        with tracer.start_root_span(
            "rag.answer",
            session_id=query.persona_id,
            tenant_id=str(current_user.id) if current_user is not None else None,
        ):
            yield _format_sse({"type": "status", "status": "Typing"})
            await _persist_turn("user", query.user_message)
            profile = _merge_onboarding_into_profile(
                _DEFAULT_PROFILE,
                request.app.state.db_engine,
                query.persona_id,
            )
            facts: list[RetrievedFact] = []
            try:
                if isinstance(chat_port, OpenAICompatiblePersonaChatAdapter):
                    try:
                        stored_profile, chunk_count, _ = await retriever.get_persona_status(query.persona_id)
                        if stored_profile is not None:
                            profile = _merge_onboarding_into_profile(
                                stored_profile,
                                request.app.state.db_engine,
                                query.persona_id,
                            )
                        if chunk_count > 0 and embedder is not None:
                            instrumented_retriever = InstrumentedRetrieverAdapter(retriever, tracer)
                            memory_adapter = PostgresPersonaMemoryAdapter(
                                instrumented_retriever,
                                embedder,
                                allowed_visibilities=tuple(body.allowed_visibilities),
                            )
                            last_user = next(
                                (t.content for t in reversed(body.history) if t.role == "user"),
                                "",
                            )
                            retrieval_query = (
                                f"{last_user} {query.user_message}".strip()
                                if last_user
                                else query.user_message
                            )
                            facts = await memory_adapter.search_persona_memory(
                                query.persona_id,
                                retrieval_query,
                                limit=5,
                            )
                    except (SQLAlchemyError, RuntimeError):
                        pass

                    with tracer.start_child_span(
                        "llm.generation",
                        attributes={
                            "model": load_settings().llm_model,
                            "input_tokens": 0,
                            "output_tokens": 0,
                            "cached_tokens": 0,
                            "cost_usd": 0.0,
                            "finish_reason": "stop",
                            "fallback_used": False,
                        },
                    ) as llm_span:
                        async for event in chat_port.stream_reply(
                            profile,
                            facts,
                            query.user_message,
                            persona_id=query.persona_id,
                            history=[t.model_dump() for t in body.history],
                        ):
                            if event.get("type") == "tool_call" and event.get("tool"):
                                with tracer.start_child_span(
                                    "tool.call",
                                    attributes={"tool_name": str(event["tool"])},
                                ):
                                    pass
                            if event.get("type") == "done" and isinstance(event.get("reply"), dict):
                                rep = event["reply"]
                                await _persist_turn(
                                    "assistant",
                                    str(rep.get("text") or ""),
                                    cited_fact_ids=list(rep.get("cited_fact_ids") or []),
                                    tool_calls_made=list(rep.get("tool_calls_made") or []),
                                    insufficient_evidence=bool(rep.get("insufficient_evidence")),
                                )
                            yield _format_sse(event)
                        llm_span.set_attribute("finish_reason", "stop")
                    return

                with tracer.start_child_span(
                    "llm.generation",
                    attributes={
                        "model": "fake",
                        "input_tokens": 0,
                        "output_tokens": 0,
                        "cached_tokens": 0,
                        "cost_usd": 0.0,
                        "finish_reason": "stop",
                        "fallback_used": False,
                    },
                ):
                    reply = await chat_port.generate_reply(profile, facts, query.user_message)
            except (LLMTransientError, TimeoutError):
                degraded = build_degraded_rag_reply(facts)
                for chunk in _chunk_text(degraded.text):
                    yield _format_sse({"type": "delta", "delta": chunk})
                yield _format_sse(
                    {
                        "type": "done",
                        "status": "degraded",
                        "reply": degraded.model_dump(),
                    }
                )
                return
            except (
                LLMClientError,
                PersonaStructuredOutputError,
                ValidationError,
                ValueError,
                RuntimeError,
                OSError,
            ) as exc:
                yield _format_sse({"type": "error", "detail": _sanitize_error_detail(exc)})
                return
            for tool_name in reply.tool_calls_made:
                with tracer.start_child_span("tool.call", attributes={"tool_name": tool_name}):
                    pass
                yield _format_sse({"type": "tool_call", "tool": tool_name})
            for chunk in _chunk_text(reply.text):
                yield _format_sse({"type": "delta", "delta": chunk})
            await _persist_turn(
                "assistant",
                reply.text,
                cited_fact_ids=reply.cited_fact_ids,
                tool_calls_made=reply.tool_calls_made,
                insufficient_evidence=reply.insufficient_evidence,
            )
            yield _format_sse(
                {
                    "type": "done",
                    "reply": reply.model_dump(),
                }
            )

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
