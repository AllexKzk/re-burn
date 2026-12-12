import json
from typing import Annotated, Any, Protocol

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.personas.domain import (
    MAX_TOOL_OUTPUT_CHARS,
    RedactedChunk,
    RetrievedFact,
    SearchPersonaMemoryArgs,
    neutralize_untrusted_text,
    scrub_pii,
    truncate_tool_output,
    validate_tool_arguments,
)

MAX_PROFILE_NOTES = 10
MAX_PROFILE_BOUNDARIES = 10
MAX_REPLY_CHARS = 2_000

NonEmptyNote = Annotated[str, Field(min_length=1, max_length=200)]


class PersonaStructuredOutputError(Exception):
    """Raised when LLM output fails structured schema or domain validation after retries."""


class PersonaProfile(BaseModel):
    """Strict structured persona style and boundaries extracted from Telegram chat archives."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    tone: str = Field(min_length=1, max_length=120)
    vocabulary_notes: list[NonEmptyNote] = Field(min_length=1, max_length=MAX_PROFILE_NOTES)
    boundaries: list[NonEmptyNote] = Field(min_length=1, max_length=MAX_PROFILE_BOUNDARIES)

    @field_validator("tone")
    @classmethod
    def _tone_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("tone must not be blank")
        return value

    @field_validator("vocabulary_notes", "boundaries")
    @classmethod
    def _items_not_blank(cls, values: list[str]) -> list[str]:
        if any(not item.strip() for item in values):
            raise ValueError("list items must not be blank")
        return values


class PersonaReply(BaseModel):
    """Strict grounded persona reply returned by a chat adapter."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    text: str = Field(min_length=1, max_length=MAX_REPLY_CHARS)
    cited_fact_ids: list[str] = Field(default_factory=list, max_length=10)
    tool_calls_made: list[str] = Field(default_factory=list, max_length=10)

    @field_validator("text")
    @classmethod
    def _text_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("reply text must not be blank")
        return value


def validate_persona_reply_grounding(
    reply: PersonaReply,
    facts: list[RetrievedFact],
) -> PersonaReply:
    """Enforce grounding business invariant: cited_fact_ids must reference provided facts."""
    allowed_ids = {fact.fact_id for fact in facts}
    unknown_ids = sorted(set(reply.cited_fact_ids) - allowed_ids)
    if unknown_ids:
        raise ValueError(f"Reply cited unknown fact_ids: {', '.join(unknown_ids)}")
    if facts and not reply.cited_fact_ids:
        raise ValueError("Reply must cite at least one provided fact_id when facts are present")
    return reply


class PersonaExtractorPort(Protocol):
    """Extracts structured persona style and boundaries from PII-redacted chunks."""

    async def extract_profile(self, chunks: list[RedactedChunk]) -> PersonaProfile: ...


class EmbeddingPort(Protocol):
    """Generates vector embeddings for redacted text chunks and queries."""

    async def embed_texts(self, texts: list[str]) -> list[list[float]]: ...


class PersonaChatPort(Protocol):
    """Generates a grounded persona reply given profile, retrieved facts, and query."""

    async def generate_reply(
        self,
        profile: PersonaProfile,
        facts: list[RetrievedFact],
        user_message: str,
    ) -> PersonaReply: ...


class JudgeEvaluatorPort(Protocol):
    """Evaluates persona grounding and boundary adherence for Week 4 evals."""

    async def evaluate_reply(
        self,
        profile: PersonaProfile,
        facts: list[RetrievedFact],
        user_message: str,
        reply: PersonaReply,
    ) -> float: ...


class PersonaReaction(BaseModel):
    """Emotional reaction or behavioral example scoped to a single persona."""

    model_config = ConfigDict(frozen=True)

    reaction_id: str
    persona_id: str
    situation: str
    reaction: str


class PersonaMemoryPort(Protocol):
    """Searches biographical facts strictly scoped to a single persona."""

    async def search_persona_memory(
        self,
        persona_id: str,
        query: str,
        limit: int,
    ) -> list[RetrievedFact]: ...


class PersonaReactionsPort(Protocol):
    """Searches emotional reactions and behavioral examples scoped to a single persona."""

    async def search_persona_reactions(
        self,
        persona_id: str,
        situation: str,
        limit: int,
    ) -> list[PersonaReaction]: ...


class PersonaToolDispatcher:
    """Validates, dispatches, scopes, and truncates read-only persona tool calls."""

    def __init__(
        self,
        memory_port: PersonaMemoryPort,
        reactions_port: PersonaReactionsPort,
        max_output_chars: int = MAX_TOOL_OUTPUT_CHARS,
    ) -> None:
        self._memory_port = memory_port
        self._reactions_port = reactions_port
        self._max_output_chars = max_output_chars

    async def dispatch(
        self,
        persona_id: str,
        tool_name: str,
        raw_args: dict[str, Any],
    ) -> str:
        """Enforce allowlist, strict schema, persona_id isolation, and output truncation."""
        if not persona_id.strip():
            raise ValueError("persona_id must not be blank")

        args = validate_tool_arguments(tool_name, raw_args)
        if isinstance(args, SearchPersonaMemoryArgs):
            facts = await self._memory_port.search_persona_memory(
                persona_id=persona_id,
                query=args.query,
                limit=args.limit,
            )
            payload = self._serialize_facts(persona_id, facts[: args.limit])
        else:
            reactions = await self._reactions_port.search_persona_reactions(
                persona_id=persona_id,
                situation=args.situation,
                limit=args.limit,
            )
            payload = self._serialize_reactions(persona_id, reactions[: args.limit])

        return truncate_tool_output(payload, max_chars=self._max_output_chars)

    @staticmethod
    def _serialize_facts(persona_id: str, facts: list[RetrievedFact]) -> str:
        items: list[dict[str, object]] = []
        for fact in facts:
            if fact.persona_id != persona_id:
                raise ValueError("Cross-tenant memory access denied")
            items.append(
                {
                    "fact_id": fact.fact_id,
                    "content": neutralize_untrusted_text(scrub_pii(fact.content)),
                    "score": fact.score,
                }
            )
        return json.dumps(items, ensure_ascii=False)

    @staticmethod
    def _serialize_reactions(persona_id: str, reactions: list[PersonaReaction]) -> str:
        items: list[dict[str, str]] = []
        for item in reactions:
            if item.persona_id != persona_id:
                raise ValueError("Cross-tenant reaction access denied")
            items.append(
                {
                    "reaction_id": item.reaction_id,
                    "situation": neutralize_untrusted_text(scrub_pii(item.situation)),
                    "reaction": neutralize_untrusted_text(scrub_pii(item.reaction)),
                }
            )
        return json.dumps(items, ensure_ascii=False)
