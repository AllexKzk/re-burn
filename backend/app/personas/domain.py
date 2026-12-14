import re
from typing import Annotated, Any

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator

MAX_ARCHIVE_MESSAGES = 500
MAX_MESSAGE_CHARS = 4_000
MAX_CHAT_QUERY_CHARS = 1_000
MAX_RETRIEVED_FACTS = 10
MAX_TOOL_QUERY_CHARS = 200
MAX_TOOL_LIMIT = 5
DEFAULT_TOOL_LIMIT = 3
MAX_TOOL_OUTPUT_CHARS = 2_000
TOOL_OUTPUT_TRUNCATION_MARKER = "\n...[TRUNCATED]"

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

_DELIMITER_TAG_RE = re.compile(r"</?\s*(system|untrusted_user_message|retrieved_fact|instructions)\b[^>]*>", re.IGNORECASE)
_SAFE_FACT_ID_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")
_SAFE_PERSONA_ID_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,64}$")


class RawChatMessage(BaseModel):
    """Single untrusted chat message from an exported Telegram/WhatsApp archive."""

    model_config = ConfigDict(extra="forbid", strict=True)

    message_id: str = Field(min_length=1, max_length=128)
    speaker: str = Field(min_length=1, max_length=128)
    text: str = Field(min_length=1, max_length=MAX_MESSAGE_CHARS)


class ArchiveIngestInput(BaseModel):
    """Bounded archive payload for the ingestion/parser pipeline (LLM10)."""

    model_config = ConfigDict(extra="forbid", strict=True)

    persona_id: str = Field(min_length=1, max_length=64)
    messages: list[RawChatMessage] = Field(min_length=1, max_length=MAX_ARCHIVE_MESSAGES)


class RedactedChunk(BaseModel):
    """PII-scrubbed chunk safe for embedding and LLM extraction (LLM02)."""

    model_config = ConfigDict(frozen=True)

    chunk_id: str
    persona_id: str
    speaker: str
    text: str


class PersonaChatQuery(BaseModel):
    """Bounded user query for the Persona Clone Agent (LLM10)."""

    model_config = ConfigDict(extra="forbid", strict=True)

    persona_id: str = Field(min_length=1, max_length=64)
    user_message: str = Field(min_length=1, max_length=MAX_CHAT_QUERY_CHARS)

    @field_validator("persona_id")
    @classmethod
    def _valid_persona_id(cls, value: str) -> str:
        if ".." in value or not _SAFE_PERSONA_ID_RE.fullmatch(value):
            raise ValueError("Invalid persona_id format")
        return value

    @field_validator("user_message")
    @classmethod
    def _non_blank_user_message(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("user_message must not be blank")
        return value


class RetrievedFact(BaseModel):
    """Biographical fact retrieved from Hybrid RAG, scoped to a single persona."""

    model_config = ConfigDict(frozen=True)

    fact_id: str
    persona_id: str
    content: str
    score: float = Field(ge=0.0, le=1.0)


class IsolatedPromptContext(BaseModel):
    """Prompt payload with system instructions separated from neutralized untrusted data (LLM01)."""

    model_config = ConfigDict(frozen=True)

    persona_id: str
    facts_block: str
    user_message_block: str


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
        )
        for msg in archive.messages
    ]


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
        sanitized_facts.append(f'<retrieved_fact id="{fact.fact_id}">{safe_fact}</retrieved_fact>')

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
