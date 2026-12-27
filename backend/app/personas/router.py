import hashlib
import json
from collections.abc import AsyncIterator, Sequence
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.adapters.llm.client import (
    LLMClientError,
    OpenAICompatibleEmbeddingAdapter,
    OpenAICompatibleLLMClient,
)
from app.adapters.llm.personas import (
    OpenAICompatiblePersonaChatAdapter,
    OpenAICompatiblePersonaExtractorAdapter,
)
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
)
from app.personas.infrastructure import (
    FakePersonaChatAdapter,
    FakePersonaMemoryAdapter,
    FakePersonaReactionsAdapter,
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
        profile = await extractor.extract_profile(redacted[:20]) if redacted else _DEFAULT_PROFILE
        author_name = _detect_author_speaker(payload, current_user)
        if author_name:
            author_boundary = (
                f"You are {author_name}; other speakers in the archive are people from your past, not the current user."
            )
            boundaries = [
                author_boundary,
                *[b for b in profile.boundaries if not b.startswith("You are ")][:9],
            ]
            profile = profile.model_copy(update={"boundaries": boundaries})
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


@router.post("/{persona_id}/chat/stream")
async def stream_persona_chat(
    persona_id: str,
    body: PersonaChatStreamRequest,
    chat_port: Annotated[PersonaChatPort, Depends(get_persona_chat_port)],
    retriever: Annotated[PostgresHybridRetrieverAdapter, Depends(get_persona_retriever)],
    embedder: Annotated[EmbeddingPort | None, Depends(get_persona_embedder)],
    current_user: Annotated[UserRecord | None, Depends(get_optional_current_user)],
) -> StreamingResponse:
    """Stream persona chat status, tool_call, delta, and completion events as SSE."""
    try:
        query = PersonaChatQuery(persona_id=persona_id, user_message=body.user_message)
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
        yield _format_sse({"type": "status", "status": "Typing"})
        await _persist_turn("user", query.user_message)
        profile = _DEFAULT_PROFILE
        facts: list[RetrievedFact] = []
        try:
            if isinstance(chat_port, OpenAICompatiblePersonaChatAdapter):
                try:
                    stored_profile, chunk_count, _ = await retriever.get_persona_status(query.persona_id)
                    if stored_profile is not None:
                        profile = stored_profile
                    if chunk_count > 0 and embedder is not None:
                        memory_adapter = PostgresPersonaMemoryAdapter(
                            retriever,
                            embedder,
                            allowed_visibilities=tuple(body.allowed_visibilities),
                        )
                        last_user = next(
                            (t.content for t in reversed(body.history) if t.role == "user"),
                            "",
                        )
                        retrieval_query = f"{last_user} {query.user_message}".strip() if last_user else query.user_message
                        facts = await memory_adapter.search_persona_memory(
                            query.persona_id,
                            retrieval_query,
                            limit=5,
                        )
                except (SQLAlchemyError, RuntimeError):
                    pass

                async for event in chat_port.stream_reply(
                    profile,
                    facts,
                    query.user_message,
                    persona_id=query.persona_id,
                    history=[t.model_dump() for t in body.history],
                ):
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
                return

            reply = await chat_port.generate_reply(profile, facts, query.user_message)
        except (LLMClientError, PersonaStructuredOutputError, ValidationError, ValueError, RuntimeError, OSError) as exc:
            yield _format_sse({"type": "error", "detail": _sanitize_error_detail(exc)})
            return
        for tool_name in reply.tool_calls_made:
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
