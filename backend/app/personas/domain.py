import re

from pydantic import BaseModel, ConfigDict, Field

MAX_ARCHIVE_MESSAGES = 500
MAX_MESSAGE_CHARS = 4_000
MAX_CHAT_QUERY_CHARS = 1_000
MAX_RETRIEVED_FACTS = 10

_PII_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bsk-[A-Za-z0-9_-]{8,}\b"), "[REDACTED_KEY]"),
    (re.compile(r"(?i)\b(password|passwd|token|secret)\s*[:=]\s*\S+"), r"\1=[REDACTED_SECRET]"),
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[REDACTED_EMAIL]"),
    (re.compile(r"\b(?:\d[ -]*?){13,19}\b"), "[REDACTED_CARD]"),
    (re.compile(r"(?<!\w)(?:\+?\d[\d\s\-()]{8,}\d)(?!\w)"), "[REDACTED_PHONE]"),
)

_DELIMITER_TAG_RE = re.compile(r"</?\s*(system|untrusted_user_message|retrieved_fact|instructions)\b[^>]*>", re.IGNORECASE)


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
        safe_fact = neutralize_untrusted_text(scrub_pii(fact.content))
        sanitized_facts.append(f'<retrieved_fact id="{fact.fact_id}">{safe_fact}</retrieved_fact>')

    safe_user_msg = neutralize_untrusted_text(query.user_message)
    return IsolatedPromptContext(
        persona_id=query.persona_id,
        facts_block="\n".join(sanitized_facts),
        user_message_block=f"<untrusted_user_message>{safe_user_msg}</untrusted_user_message>",
    )
