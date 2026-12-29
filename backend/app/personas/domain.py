import hashlib
import json
import math
import re
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator

MAX_ARCHIVE_MESSAGES = 10_000
MAX_TELEGRAM_RAW_MESSAGES = 10_000
MAX_MESSAGE_CHARS = 4_000
MAX_CHAT_QUERY_CHARS = 1_000
MAX_RETRIEVED_FACTS = 10
MAX_TOOL_QUERY_CHARS = 200
MAX_TOOL_LIMIT = 5
DEFAULT_TOOL_LIMIT = 3
MAX_TOOL_OUTPUT_CHARS = 2_000
TOOL_OUTPUT_TRUNCATION_MARKER = "\n...[TRUNCATED]"
DEFAULT_RRF_K = 60
MAX_RRF_K = 1_000
DEFAULT_SESSION_GAP_SECONDS = 1_800
DEFAULT_CHUNK_MAX_CHARS = 1_500
DEFAULT_STYLE_SAMPLE_SIZE = 150
STYLE_SAMPLE_MAX_MESSAGE_CHARS = 500

VisibilityCircle = Literal["public", "family", "friends", "colleagues"]
DEFAULT_VISIBILITY: VisibilityCircle = "public"
DEFAULT_ALLOWED_VISIBILITIES: tuple[VisibilityCircle, ...] = ("public",)

ALLOWED_PERSONA_TOOLS: frozenset[str] = frozenset(
    {
        "search_persona_memory",
        "search_persona_reactions",
    }
)

_PII_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bsk-[A-Za-z0-9_-]{8,}\b"), "[REDACTED_KEY]"),
    (re.compile(r"(?i)\b(password|passwd|token|secret)\s*[:=]\s*\S+"), r"\1=[REDACTED_SECRET]"),
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[REDACTED_EMAIL]"),
    (re.compile(r"\b(?:\d[ -]*?){13,19}\b"), "[REDACTED_CARD]"),
    (re.compile(r"(?<!\w)(?:\+?\d[\d\s\-()]{8,}\d)(?!\w)"), "[REDACTED_PHONE]"),
)

_DELIMITER_TAG_RE = re.compile(
    r"</?\s*(system|untrusted_user_message|retrieved_fact|retrieved_chunk|instructions)\b[^>]*>",
    re.IGNORECASE,
)
_SAFE_FACT_ID_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")
_SAFE_PERSONA_ID_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,64}$")


def _validate_persona_id(value: str) -> str:
    """Reject blank, path-traversal, or non-allowlisted persona identifiers."""
    if ".." in value or not _SAFE_PERSONA_ID_RE.fullmatch(value):
        raise ValueError("Invalid persona_id format")
    return value


def _require_non_blank(value: str) -> str:
    """Reject whitespace-only text inputs."""
    if not value.strip():
        raise ValueError("Value must not be blank")
    return value


PersonaId = Annotated[
    str,
    Field(min_length=1, max_length=64),
    AfterValidator(_validate_persona_id),
]
FactId = Annotated[
    str,
    Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.:-]{1,128}$"),
]
NonBlankChatQuery = Annotated[
    str,
    Field(min_length=1, max_length=MAX_CHAT_QUERY_CHARS),
    AfterValidator(_require_non_blank),
]
NonBlankFactContent = Annotated[
    str,
    Field(min_length=1, max_length=MAX_MESSAGE_CHARS),
    AfterValidator(_require_non_blank),
]


class RawChatMessage(BaseModel):
    """Single untrusted chat message from an exported Telegram/WhatsApp archive."""

    model_config = ConfigDict(extra="forbid", strict=True)

    message_id: str = Field(min_length=1, max_length=128)
    speaker: str = Field(min_length=1, max_length=128)
    text: str = Field(min_length=1, max_length=MAX_MESSAGE_CHARS)
    timestamp: datetime | None = None


class ArchiveIngestInput(BaseModel):
    """Bounded archive payload for the ingestion/parser pipeline (LLM10)."""

    model_config = ConfigDict(extra="forbid", strict=True)

    persona_id: PersonaId
    messages: list[RawChatMessage] = Field(min_length=1, max_length=MAX_ARCHIVE_MESSAGES)
    visibility: VisibilityCircle = DEFAULT_VISIBILITY


class RedactedChunk(BaseModel):
    """PII-scrubbed chunk safe for embedding and LLM extraction (LLM02)."""

    model_config = ConfigDict(frozen=True)

    chunk_id: str
    persona_id: str
    speaker: str
    text: str
    timestamp: datetime | None = None
    visibility: VisibilityCircle = DEFAULT_VISIBILITY


class PersonaChatQuery(BaseModel):
    """Bounded user query for the Persona Clone Agent (LLM10)."""

    model_config = ConfigDict(extra="forbid", strict=True)

    persona_id: PersonaId
    user_message: NonBlankChatQuery


class RetrievedFact(BaseModel):
    """Biographical fact retrieved from Hybrid RAG, scoped to a single persona."""

    model_config = ConfigDict(frozen=True)

    fact_id: str
    persona_id: str
    content: str
    score: float = Field(ge=0.0, le=1.0)
    visibility: VisibilityCircle = DEFAULT_VISIBILITY


class HybridSearchQuery(BaseModel):
    """Validated query contract for persona-scoped Hybrid RAG retrieval."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    persona_id: PersonaId
    query_text: NonBlankChatQuery
    limit: int = Field(default=DEFAULT_TOOL_LIMIT, ge=1, le=MAX_RETRIEVED_FACTS)
    rrf_k: int = Field(default=DEFAULT_RRF_K, ge=1, le=MAX_RRF_K)
    allowed_visibilities: tuple[VisibilityCircle, ...] = Field(
        default=DEFAULT_ALLOWED_VISIBILITIES,
        min_length=1,
    )

    @field_validator("allowed_visibilities", mode="before")
    @classmethod
    def _normalize_allowed_visibilities(cls, value: Any) -> Any:
        if not isinstance(value, (list, tuple)):
            return value
        deduped: list[Any] = []
        for item in value:
            if not isinstance(item, str) or item not in deduped:
                deduped.append(item)
        return tuple(deduped)


class IndexedFactDocument(BaseModel):
    """PII-scrubbed biographical fact paired with its vector embedding for RAG indexing."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    fact_id: FactId
    persona_id: PersonaId
    content: NonBlankFactContent
    embedding: tuple[float, ...] = Field(min_length=1)
    content_hash: str = ""
    visibility: VisibilityCircle = DEFAULT_VISIBILITY

    @field_validator("embedding")
    @classmethod
    def _finite_embedding(cls, value: tuple[float, ...]) -> tuple[float, ...]:
        if not all(math.isfinite(item) for item in value):
            raise ValueError("embedding must contain only finite floats")
        return value


class RankedFactCandidate(BaseModel):
    """Single-channel retrieval candidate (vector or full-text) with 1-based rank."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    fact_id: FactId
    persona_id: PersonaId
    content: NonBlankFactContent
    rank: int = Field(ge=1)
    visibility: VisibilityCircle = DEFAULT_VISIBILITY


def _validate_rrf_bounds(limit: int, rrf_k: int) -> None:
    """Validate Reciprocal Rank Fusion limit and k parameters."""
    if limit < 1 or limit > MAX_RETRIEVED_FACTS:
        raise ValueError(f"limit must be between 1 and {MAX_RETRIEVED_FACTS}")
    if rrf_k < 1 or rrf_k > MAX_RRF_K:
        raise ValueError(f"rrf_k must be between 1 and {MAX_RRF_K}")


def fuse_hybrid_rankings(
    *,
    persona_id: str,
    vector_candidates: Sequence[RankedFactCandidate],
    fts_candidates: Sequence[RankedFactCandidate],
    limit: int = DEFAULT_TOOL_LIMIT,
    rrf_k: int = DEFAULT_RRF_K,
) -> list[RetrievedFact]:
    """Combine vector and full-text candidates using Reciprocal Rank Fusion (RRF)."""
    _validate_rrf_bounds(limit, rrf_k)

    scores: dict[str, float] = {}
    contents: dict[str, str] = {}
    visibilities: dict[str, VisibilityCircle] = {}
    for candidate in (*vector_candidates, *fts_candidates):
        if candidate.persona_id != persona_id:
            raise ValueError("Cross-tenant candidate access denied")
        existing_vis = visibilities.get(candidate.fact_id)
        if existing_vis is not None and existing_vis != candidate.visibility:
            raise ValueError(f"Conflicting visibility for fact_id '{candidate.fact_id}'")
        visibilities[candidate.fact_id] = candidate.visibility
        scores[candidate.fact_id] = scores.get(candidate.fact_id, 0.0) + (1.0 / (rrf_k + candidate.rank))
        contents.setdefault(candidate.fact_id, candidate.content)

    max_possible = 2.0 / (rrf_k + 1)
    ranked_ids = sorted(scores, key=lambda fid: (-scores[fid], fid))[:limit]
    return [
        RetrievedFact(
            fact_id=fid,
            persona_id=persona_id,
            content=contents[fid],
            score=min(1.0, scores[fid] / max_possible),
            visibility=visibilities[fid],
        )
        for fid in ranked_ids
    ]


class ChunkedArchiveFact(BaseModel):
    """Session- and Q&A-grouped archive chunk ready for embedding and idempotent indexing."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    fact_id: str
    persona_id: str
    content: str
    content_hash: str
    message_ids: tuple[str, ...]
    visibility: VisibilityCircle = DEFAULT_VISIBILITY


def _is_question_message(text: str) -> bool:
    """Detect whether a chat message ends with a question mark (starts a Q&A turn)."""
    return text.rstrip().endswith("?")


def _build_chunk_header(messages: Sequence[RedactedChunk]) -> str:
    """Build a deterministic metadata header (session timestamp + unique speakers)."""
    speakers: list[str] = []
    for msg in messages:
        if msg.speaker not in speakers:
            speakers.append(msg.speaker)
    speakers_part = f"Speakers: {', '.join(speakers)}"
    first_ts = next((msg.timestamp for msg in messages if msg.timestamp is not None), None)
    if first_ts is not None:
        return f"[Session: {first_ts.strftime('%Y-%m-%d %H:%M')} | {speakers_part}]"
    return f"[{speakers_part}]"


def _finalize_chunk(messages: Sequence[RedactedChunk]) -> ChunkedArchiveFact:
    """Assemble contextual header, message lines, deterministic fact_id, and SHA-256 hash."""
    persona_id = messages[0].persona_id
    visibility = messages[0].visibility
    header = _build_chunk_header(messages)
    body = "\n".join(f"{msg.speaker}: {msg.text}" for msg in messages)
    content = f"{header}\n{body}"
    # Deterministic fact_id anchored to persona_id + visibility + opening message.
    id_seed = f"{persona_id}:{visibility}:{messages[0].chunk_id}".encode()
    fact_id = f"chunk-{hashlib.sha256(id_seed).hexdigest()[:24]}"
    content_hash = hashlib.sha256(f"{visibility}\x00{content}".encode()).hexdigest()
    return ChunkedArchiveFact(
        fact_id=fact_id,
        persona_id=persona_id,
        content=content,
        content_hash=content_hash,
        message_ids=tuple(msg.chunk_id for msg in messages),
        visibility=visibility,
    )


def _validate_chunk_batch(
    chunks: Sequence[RedactedChunk],
    *,
    session_gap_seconds: int,
    max_chunk_chars: int,
) -> None:
    """Validate chunking parameters and single-persona, single-circle batch invariants."""
    if session_gap_seconds < 1:
        raise ValueError("session_gap_seconds must be at least 1")
    if max_chunk_chars < 1 or max_chunk_chars > MAX_MESSAGE_CHARS:
        raise ValueError(f"max_chunk_chars must be between 1 and {MAX_MESSAGE_CHARS}")

    persona_id = chunks[0].persona_id
    visibility = chunks[0].visibility
    for item in chunks:
        if item.persona_id != persona_id:
            raise ValueError("All chunks in a batch must belong to the same persona_id")
        if item.visibility != visibility:
            raise ValueError("All chunks in a batch must share the same visibility")


def _exceeds_session_gap(prev: RedactedChunk, curr: RedactedChunk, gap_seconds: int) -> bool:
    """Return True when both messages carry timestamps separated by more than `gap_seconds`."""
    if prev.timestamp is None or curr.timestamp is None:
        return False
    return (curr.timestamp - prev.timestamp).total_seconds() > gap_seconds


def _should_flush_chunk(
    current: Sequence[RedactedChunk],
    current_chars: int,
    has_non_question: bool,
    msg: RedactedChunk,
    msg_line_len: int,
    *,
    session_gap_seconds: int,
    max_chunk_chars: int,
) -> bool:
    """Determine whether `msg` starts a new Q&A or session chunk."""
    if not current:
        return False
    return (
        _exceeds_session_gap(current[-1], msg, session_gap_seconds)
        or current_chars + msg_line_len > max_chunk_chars
        or (has_non_question and _is_question_message(msg.text))
    )


def chunk_redacted_messages(
    chunks: Sequence[RedactedChunk],
    *,
    session_gap_seconds: int = DEFAULT_SESSION_GAP_SECONDS,
    max_chunk_chars: int = DEFAULT_CHUNK_MAX_CHARS,
) -> list[ChunkedArchiveFact]:
    """Group redacted chat messages into Q&A-aware session chunks without splitting messages.

    Rules:
    - Split into new session when timestamp gap exceeds `session_gap_seconds`.
    - Never split a single message across chunks.
    - Merge short follow-up replies; start a new chunk on a new question only after
      the current chunk already contains at least one non-question/answer message.
    """
    if not chunks:
        return []
    _validate_chunk_batch(
        chunks,
        session_gap_seconds=session_gap_seconds,
        max_chunk_chars=max_chunk_chars,
    )

    result: list[ChunkedArchiveFact] = []
    current: list[RedactedChunk] = []
    current_chars = 0
    has_non_question = False

    for msg in chunks:
        msg_line_len = len(msg.speaker) + len(msg.text) + 3  # "speaker: text\n"
        if _should_flush_chunk(
            current,
            current_chars,
            has_non_question,
            msg,
            msg_line_len,
            session_gap_seconds=session_gap_seconds,
            max_chunk_chars=max_chunk_chars,
        ):
            result.append(_finalize_chunk(current))
            current = []
            current_chars = 0
            has_non_question = False

        current.append(msg)
        current_chars += msg_line_len
        has_non_question = has_non_question or not _is_question_message(msg.text)

    result.append(_finalize_chunk(current))
    return result


class IsolatedPromptContext(BaseModel):
    """Prompt payload with system instructions separated from neutralized untrusted data (LLM01)."""

    model_config = ConfigDict(frozen=True)

    persona_id: str
    facts_block: str
    user_message_block: str


def select_style_sample(
    chunks: Sequence[RedactedChunk],
    *,
    author_speaker: str | None,
    limit: int = DEFAULT_STYLE_SAMPLE_SIZE,
) -> list[RedactedChunk]:
    """Pick the author's messages evenly across the archive (all speakers if author is unknown)."""
    if limit < 1:
        raise ValueError("limit must be at least 1")
    author = author_speaker.strip() if author_speaker else ""
    authored = [c for c in chunks if author and c.speaker.strip() == author]
    pool = authored or list(chunks)
    if len(pool) > limit:
        pool = [pool[i * len(pool) // limit] for i in range(limit)]
    return [
        c.model_copy(update={"text": c.text[:STYLE_SAMPLE_MAX_MESSAGE_CHARS]})
        for c in pool
    ]


def scrub_pii(text: str) -> str:
    """Deterministically mask PII and credentials before chunking, embedding, or LLM calls."""
    cleaned = text
    for pattern, replacement in _PII_PATTERNS:
        cleaned = pattern.sub(replacement, cleaned)
    return cleaned


def neutralize_untrusted_text(text: str) -> str:
    """Escape XML-like control tags so untrusted text cannot break prompt delimiters."""
    return _DELIMITER_TAG_RE.sub("[ESCAPED_TAG]", text)


def redact_archive_messages(archive: ArchiveIngestInput) -> list[RedactedChunk]:
    """Validate archive bounds, scrub PII, and neutralize control tags before storage/LLM."""
    return [
        RedactedChunk(
            chunk_id=msg.message_id,
            persona_id=archive.persona_id,
            speaker=neutralize_untrusted_text(scrub_pii(msg.speaker)),
            text=neutralize_untrusted_text(scrub_pii(msg.text)),
            timestamp=msg.timestamp,
            visibility=archive.visibility,
        )
        for msg in archive.messages
    ]


class _TelegramTextEntity(BaseModel):
    """Rich-text entity fragment inside a Telegram Desktop message `text` array."""

    model_config = ConfigDict(strict=True)

    text: str


class _TelegramMessageEntry(BaseModel):
    """Typed boundary model for a single `type == "message"` Telegram Desktop entry."""

    model_config = ConfigDict(populate_by_name=True, strict=True)

    id: int | str
    date: str | None = None
    from_name: str | None = Field(default=None, alias="from")
    actor: str | None = None
    from_id: int | str | None = None
    text: str | list[str | _TelegramTextEntity] = ""


class _TelegramExportRoot(BaseModel):
    """Typed boundary model for the top-level Telegram Desktop `result.json` payload."""

    messages: list[dict[str, Any]] = Field(min_length=1, max_length=MAX_TELEGRAM_RAW_MESSAGES)


def _load_telegram_root(payload: Mapping[str, Any] | str | bytes) -> _TelegramExportRoot:
    """Parse a raw JSON string/bytes or mapping into a validated Telegram export root."""
    if isinstance(payload, (str, bytes)):
        return _TelegramExportRoot.model_validate_json(payload)
    return _TelegramExportRoot.model_validate(payload)


def _flatten_telegram_text(raw_text: str | list[str | _TelegramTextEntity]) -> str:
    """Flatten Telegram plain string or rich-text entity array into a single string."""
    if isinstance(raw_text, str):
        return raw_text
    return "".join(part if isinstance(part, str) else part.text for part in raw_text)


def _parse_telegram_speaker(item: _TelegramMessageEntry, message_id: str) -> str:
    """Extract a non-blank speaker label from standard Telegram Desktop message fields."""
    for candidate in (item.from_name, item.actor, item.from_id):
        if candidate is not None:
            label = str(candidate).strip()
            if label:
                return label
    raise ValueError(f"Telegram message '{message_id}' is missing speaker")


def _parse_telegram_timestamp(raw_date: str | None) -> datetime | None:
    """Parse Telegram Desktop ISO-8601 date string, normalizing naive timestamps to UTC."""
    if raw_date is None:
        return None
    parsed = datetime.fromisoformat(raw_date.strip())
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


def _parse_telegram_message_entry(entry: Mapping[str, Any]) -> RawChatMessage | None:
    """Convert one Telegram message dict into RawChatMessage, skipping service/empty entries."""
    if entry.get("type") != "message":
        return None
    item = _TelegramMessageEntry.model_validate(entry)
    text = _flatten_telegram_text(item.text)
    if not text.strip():
        return None
    message_id = str(item.id).strip()
    if not message_id:
        raise ValueError("Telegram message is missing a valid 'id'")
    return RawChatMessage(
        message_id=message_id,
        speaker=_parse_telegram_speaker(item, message_id),
        text=text,
        timestamp=_parse_telegram_timestamp(item.date),
    )


def parse_telegram_export(
    payload: Mapping[str, Any] | str | bytes,
    *,
    persona_id: str,
    visibility: VisibilityCircle = DEFAULT_VISIBILITY,
) -> ArchiveIngestInput:
    """Parse a standard Telegram Desktop `result.json` export into bounded `ArchiveIngestInput`."""
    root = _load_telegram_root(payload)
    messages = [
        parsed
        for entry in root.messages
        if (parsed := _parse_telegram_message_entry(entry)) is not None
    ]
    return ArchiveIngestInput(
        persona_id=persona_id,
        visibility=visibility,
        messages=messages,
    )


def build_isolated_prompt_context(
    query: PersonaChatQuery,
    facts: list[RetrievedFact],
) -> IsolatedPromptContext:
    """Enforce persona scope on RAG facts and isolate untrusted user/fact text (LLM01/LLM08)."""
    if len(facts) > MAX_RETRIEVED_FACTS:
        raise ValueError(f"Too many retrieved facts: {len(facts)} > {MAX_RETRIEVED_FACTS}")

    sanitized_facts: list[str] = []
    for fact in facts:
        if fact.persona_id != query.persona_id:
            raise ValueError("Cross-tenant fact access denied")
        if not _SAFE_FACT_ID_RE.fullmatch(fact.fact_id):
            raise ValueError("Invalid fact_id")
        safe_fact = neutralize_untrusted_text(scrub_pii(fact.content))
        sanitized_facts.append(
            f'<retrieved_fact id="{fact.fact_id}" source="chat_archive" visibility="{fact.visibility}">'
            f"{safe_fact}</retrieved_fact>"
        )

    safe_user_msg = neutralize_untrusted_text(query.user_message)
    return IsolatedPromptContext(
        persona_id=query.persona_id,
        facts_block="\n".join(sanitized_facts),
        user_message_block=f"<untrusted_user_message>{safe_user_msg}</untrusted_user_message>",
    )


def _validate_safe_tool_text(value: str) -> str:
    """Reject blank strings, null bytes, path traversal, and prompt-delimiter control tags."""
    if not value.strip():
        raise ValueError("Tool query cannot be blank")
    if "\x00" in value:
        raise ValueError("Null bytes are not allowed in tool arguments")
    if ".." in value or "/" in value or "\\" in value:
        raise ValueError("Path traversal characters are not allowed in tool arguments")
    if _DELIMITER_TAG_RE.search(value):
        raise ValueError("Control delimiter tags are not allowed in tool arguments")
    return value


SafeToolText = Annotated[
    str,
    Field(min_length=1, max_length=MAX_TOOL_QUERY_CHARS),
    AfterValidator(_validate_safe_tool_text),
]


class SearchPersonaMemoryArgs(BaseModel):
    """Strict validated arguments for the read-only search_persona_memory tool."""

    model_config = ConfigDict(extra="forbid", strict=True)

    query: SafeToolText
    limit: int = Field(default=DEFAULT_TOOL_LIMIT, ge=1, le=MAX_TOOL_LIMIT)


class SearchPersonaReactionsArgs(BaseModel):
    """Strict validated arguments for the read-only search_persona_reactions tool."""

    model_config = ConfigDict(extra="forbid", strict=True)

    situation: SafeToolText
    limit: int = Field(default=DEFAULT_TOOL_LIMIT, ge=1, le=MAX_TOOL_LIMIT)


PersonaToolArgs = SearchPersonaMemoryArgs | SearchPersonaReactionsArgs

_TOOL_ARG_MODELS: dict[str, type[SearchPersonaMemoryArgs] | type[SearchPersonaReactionsArgs]] = {
    "search_persona_memory": SearchPersonaMemoryArgs,
    "search_persona_reactions": SearchPersonaReactionsArgs,
}


def validate_allowed_tool_name(tool_name: str) -> str:
    """Enforce the explicit persona tool allowlist before any argument parsing or dispatch."""
    if tool_name not in ALLOWED_PERSONA_TOOLS:
        raise ValueError(f"Tool '{tool_name}' is not allowed")
    return tool_name


def validate_tool_arguments(tool_name: str, raw_args: dict[str, Any]) -> PersonaToolArgs:
    """Validate tool name against allowlist and parse strict arguments before execution."""
    allowed_name = validate_allowed_tool_name(tool_name)
    model_cls = _TOOL_ARG_MODELS[allowed_name]
    return model_cls.model_validate(raw_args)


def truncate_tool_output(output: str, max_chars: int = MAX_TOOL_OUTPUT_CHARS) -> str:
    """Deterministically cap tool output length with an explicit truncation marker."""
    if max_chars < 1:
        raise ValueError("max_chars must be at least 1")
    if len(output) <= max_chars:
        return output
    if max_chars <= len(TOOL_OUTPUT_TRUNCATION_MARKER):
        return output[:max_chars]
    keep = max_chars - len(TOOL_OUTPUT_TRUNCATION_MARKER)
    return f"{output[:keep]}{TOOL_OUTPUT_TRUNCATION_MARKER}"


StopReason = Literal[
    "completed",
    "max_steps_reached",
    "budget_exceeded",
    "loop_detected",
    "awaiting_approval",
]


class ToolSpec(BaseModel):
    """Metadata, JSON Schema, and safety flags for an agent-callable tool."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str = Field(min_length=1, max_length=128)
    description: str = Field(min_length=1, max_length=500)
    parameters: dict[str, Any] = Field(default_factory=dict)
    is_destructive: bool = False
    read_only: bool = True


class ToolCallRequest(BaseModel):
    """Structured tool invocation requested by an LLM step."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    call_id: str = Field(min_length=1, max_length=128)
    tool_name: str = Field(min_length=1, max_length=128)
    arguments: dict[str, Any] = Field(default_factory=dict)


class ToolResult(BaseModel):
    """Normalized output returned by a ToolExecutorPort implementation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    tool_name: str = Field(min_length=1, max_length=128)
    output: str
    is_error: bool = False
    facts: tuple[RetrievedFact, ...] = ()


class ToolCallRecord(BaseModel):
    """Audit entry for a single tool invocation inside an agent run."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    step: int = Field(ge=1)
    call_id: str = Field(min_length=1, max_length=128)
    tool_name: str = Field(min_length=1, max_length=128)
    arguments: dict[str, Any] = Field(default_factory=dict)
    output: str
    is_error: bool = False


class AgentMessage(BaseModel):
    """Single message in an agent ReAct conversation history."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    role: Literal["system", "user", "assistant", "tool"]
    content: str = ""
    tool_calls: tuple[ToolCallRequest, ...] = ()
    tool_call_id: str | None = None
    tool_name: str | None = None


class PendingApproval(BaseModel):
    """Destructive tool call paused for human-in-the-loop (HITL) approval."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    call_id: str = Field(min_length=1, max_length=128)
    tool_name: str = Field(min_length=1, max_length=128)
    arguments: dict[str, Any] = Field(default_factory=dict)


class AgentState(BaseModel):
    """Snapshot of a ReAct agent execution state (usable for HITL resume)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    goal: str = Field(min_length=1, max_length=MAX_CHAT_QUERY_CHARS)
    messages: tuple[AgentMessage, ...] = ()
    step_count: int = Field(default=0, ge=0)
    total_tokens: int = Field(default=0, ge=0)
    tool_history: tuple[ToolCallRecord, ...] = ()
    pending_approval: PendingApproval | None = None


class AgentResult(BaseModel):
    """Final structured outcome of an AgentRunner execution."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    goal: str
    stop_reason: StopReason
    final_answer: str | None = None
    messages: tuple[AgentMessage, ...] = ()
    step_count: int = Field(ge=0)
    total_tokens: int = Field(ge=0)
    tool_history: tuple[ToolCallRecord, ...] = ()
    pending_approval: PendingApproval | None = None


def canonical_tool_call_key(tool_name: str, arguments: Mapping[str, Any]) -> str:
    """Produce a deterministic signature for doom-loop detection."""
    serialized = json.dumps(
        arguments,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return f"{tool_name}:{serialized}"
