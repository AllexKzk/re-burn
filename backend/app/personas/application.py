import json
from collections.abc import Sequence
from typing import Annotated, Any, Protocol

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.personas.domain import (
    DEFAULT_CHUNK_MAX_CHARS,
    DEFAULT_SESSION_GAP_SECONDS,
    MAX_TOOL_OUTPUT_CHARS,
    AgentMessage,
    AgentResult,
    AgentState,
    ArchiveIngestInput,
    FactId,
    HybridSearchQuery,
    IndexedFactDocument,
    PendingApproval,
    RedactedChunk,
    RetrievedFact,
    SearchPersonaMemoryArgs,
    StopReason,
    ToolCallRecord,
    ToolCallRequest,
    ToolResult,
    ToolSpec,
    VisibilityCircle,
    canonical_tool_call_key,
    chunk_redacted_messages,
    neutralize_untrusted_text,
    redact_archive_messages,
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


class Citation(BaseModel):
    """Exact source chunk reference and verbatim quote supporting a persona reply."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    chunk_id: FactId
    quote: str = Field(min_length=1, max_length=500)

    @field_validator("quote")
    @classmethod
    def _quote_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("citation quote must not be blank")
        return value


class PersonaReply(BaseModel):
    """Strict grounded persona reply returned by a chat adapter."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    text: str = Field(min_length=1, max_length=MAX_REPLY_CHARS)
    citations: list[Citation] = Field(default_factory=list, max_length=10)
    insufficient_evidence: bool = False
    cited_fact_ids: list[str] = Field(default_factory=list, max_length=10)
    tool_calls_made: list[str] = Field(default_factory=list, max_length=10)

    @model_validator(mode="before")
    @classmethod
    def _accept_answer_alias(cls, data: Any) -> Any:
        if isinstance(data, dict) and "answer" in data and "text" not in data:
            normalized = dict(data)
            normalized["text"] = normalized.pop("answer")
            return normalized
        return data

    @field_validator("text")
    @classmethod
    def _text_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("reply text must not be blank")
        return value

    @model_validator(mode="after")
    def _sync_cited_fact_ids(self) -> "PersonaReply":
        if self.citations and not self.cited_fact_ids:
            derived: list[str] = []
            for citation in self.citations:
                if citation.chunk_id not in derived:
                    derived.append(citation.chunk_id)
            object.__setattr__(self, "cited_fact_ids", derived)
        return self

    @property
    def answer(self) -> str:
        """Backward/Step-4 alias for reply text."""
        return self.text


def validate_persona_reply_grounding(
    reply: PersonaReply,
    facts: list[RetrievedFact],
) -> PersonaReply:
    """Enforce grounding and abstention invariants across citations and cited_fact_ids."""
    allowed_ids = {fact.fact_id for fact in facts}
    all_cited_ids = {c.chunk_id for c in reply.citations} | set(reply.cited_fact_ids)
    unknown_ids = sorted(all_cited_ids - allowed_ids)
    if unknown_ids:
        raise ValueError(f"Reply cited unknown fact_ids: {', '.join(unknown_ids)}")

    has_any_citation = bool(reply.citations or reply.cited_fact_ids)
    if reply.insufficient_evidence:
        if has_any_citation:
            raise ValueError("Reply must not cite facts when insufficient_evidence=True")
        return reply

    if not facts:
        raise ValueError("Reply must set insufficient_evidence=True when no facts are provided")

    if not has_any_citation:
        raise ValueError("Reply must cite at least one provided fact_id when facts are present")
    return reply


class PersonaExtractorPort(Protocol):
    """Extracts structured persona style and boundaries from PII-redacted chunks."""

    async def extract_profile(self, chunks: list[RedactedChunk]) -> PersonaProfile: ...


class EmbeddingPort(Protocol):
    """Generates vector embeddings for redacted text chunks and queries.

    Invariants:
    - Callers must scrub PII before passing texts here (no raw chat logs).
    - Returned vectors preserve the 1:1 order and length of `texts`,
      with identical dimensionality matching the configured vector index.
    """

    async def embed_texts(self, texts: list[str]) -> list[list[float]]: ...


class RetrieverPort(Protocol):
    """Indexes and retrieves persona-scoped biographical facts via Hybrid RAG.

    Combines dense vector similarity (semantic match) with full-text search
    (exact keyword/name match) and merges them via Reciprocal Rank Fusion (RRF).
    Every operation must strictly isolate data by `persona_id`.
    """

    async def get_indexed_hashes(
        self,
        persona_id: str,
        visibility: VisibilityCircle | None = None,
    ) -> dict[str, str]:
        """Return `{fact_id: content_hash}` currently stored for `persona_id`."""
        ...

    async def index_facts(self, facts: list[IndexedFactDocument]) -> None:
        """Persist or update PII-scrubbed facts and their embeddings."""
        ...

    async def delete_stale_facts(
        self,
        persona_id: str,
        active_fact_ids: Sequence[str],
        visibility: VisibilityCircle | None = None,
    ) -> int:
        """Remove facts for `persona_id` not present in `active_fact_ids`."""
        ...

    async def search_hybrid(
        self,
        query: HybridSearchQuery,
        query_embedding: Sequence[float],
    ) -> list[RetrievedFact]:
        """Run hybrid (vector + full-text) search for a single persona."""
        ...


class ArchiveIndexingReport(BaseModel):
    """Summary of an idempotent archive indexing run."""

    model_config = ConfigDict(frozen=True)

    total_chunks: int
    indexed_chunks: int
    skipped_unchanged: int
    deleted_stale: int


class PersonaArchiveIndexer:
    """Idempotent ingestion pipeline: PII scrub -> Q&A chunking -> embed diff -> upsert -> prune."""

    def __init__(
        self,
        embedder: EmbeddingPort,
        retriever: RetrieverPort,
        *,
        session_gap_seconds: int = DEFAULT_SESSION_GAP_SECONDS,
        max_chunk_chars: int = DEFAULT_CHUNK_MAX_CHARS,
    ) -> None:
        self._embedder = embedder
        self._retriever = retriever
        self._session_gap_seconds = session_gap_seconds
        self._max_chunk_chars = max_chunk_chars

    async def index_archive(
        self,
        archive: ArchiveIngestInput,
        *,
        append: bool = False,
        fact_id_prefix: str = "",
    ) -> ArchiveIndexingReport:
        """Scrub, chunk, embed only changed chunks, upsert, and optionally prune stale facts."""
        redacted = redact_archive_messages(archive)
        chunks = chunk_redacted_messages(
            redacted,
            session_gap_seconds=self._session_gap_seconds,
            max_chunk_chars=self._max_chunk_chars,
        )
        existing_hashes = await self._retriever.get_indexed_hashes(
            archive.persona_id,
            visibility=archive.visibility,
        )

        def _scoped_id(raw_id: str) -> str:
            return f"{fact_id_prefix}-{raw_id}" if fact_id_prefix else raw_id

        changed = [
            chunk
            for chunk in chunks
            if existing_hashes.get(_scoped_id(chunk.fact_id)) != chunk.content_hash
        ]
        if changed:
            embeddings = await self._embedder.embed_texts([chunk.content for chunk in changed])
            if len(embeddings) != len(changed):
                raise ValueError(
                    f"Embedding count mismatch: expected {len(changed)}, got {len(embeddings)}"
                )
            docs = [
                IndexedFactDocument(
                    fact_id=_scoped_id(chunk.fact_id),
                    persona_id=chunk.persona_id,
                    content=chunk.content,
                    embedding=tuple(vector),
                    content_hash=chunk.content_hash,
                    visibility=archive.visibility,
                )
                for chunk, vector in zip(changed, embeddings, strict=True)
            ]
            await self._retriever.index_facts(docs)

        active_ids = [_scoped_id(chunk.fact_id) for chunk in chunks]
        deleted_stale = (
            0
            if append
            else await self._retriever.delete_stale_facts(
                archive.persona_id,
                active_ids,
                visibility=archive.visibility,
            )
        )
        return ArchiveIndexingReport(
            total_chunks=len(chunks),
            indexed_chunks=len(changed),
            skipped_unchanged=len(chunks) - len(changed),
            deleted_stale=deleted_stale,
        )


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
        output, _ = await self.dispatch_with_facts(persona_id, tool_name, raw_args)
        return output

    async def dispatch_with_facts(
        self,
        persona_id: str,
        tool_name: str,
        raw_args: dict[str, Any],
    ) -> tuple[str, list[RetrievedFact]]:
        """Dispatch a tool call and also return any retrieved facts for citation grounding."""
        if not persona_id.strip():
            raise ValueError("persona_id must not be blank")

        args = validate_tool_arguments(tool_name, raw_args)
        fetched_facts: list[RetrievedFact] = []
        if isinstance(args, SearchPersonaMemoryArgs):
            facts = await self._memory_port.search_persona_memory(
                persona_id=persona_id,
                query=args.query,
                limit=args.limit,
            )
            fetched_facts = list(facts[: args.limit])
            payload = self._serialize_facts(persona_id, fetched_facts)
        else:
            reactions = await self._reactions_port.search_persona_reactions(
                persona_id=persona_id,
                situation=args.situation,
                limit=args.limit,
            )
            payload = self._serialize_reactions(persona_id, reactions[: args.limit])

        return truncate_tool_output(payload, max_chars=self._max_output_chars), fetched_facts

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


class LLMResponse(BaseModel):
    """Normalized single-step completion returned by an LLMPort."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    content: str = ""
    tool_calls: tuple[ToolCallRequest, ...] = ()
    tokens_used: int = Field(default=0, ge=0)


class LLMPort(Protocol):
    """Abstract LLM completion port consumed by AgentRunner."""

    async def complete(
        self,
        messages: Sequence[AgentMessage],
        tools: Sequence[ToolSpec],
    ) -> LLMResponse: ...


class ToolExecutorPort(Protocol):
    """Abstract tool discovery and execution port consumed by AgentRunner."""

    async def list_tools(self) -> list[ToolSpec]: ...

    async def execute(self, tool_name: str, arguments: dict[str, Any]) -> ToolResult: ...


DEFAULT_AGENT_MAX_STEPS = 4
DEFAULT_AGENT_MAX_TOKENS = 8_000
DEFAULT_LOOP_THRESHOLD = 3


class AgentRunner:
    """ReAct multi-step agent loop with max_steps, token_budget, doom-loop, and HITL gates."""

    def __init__(
        self,
        llm: LLMPort,
        tool_executor: ToolExecutorPort,
        *,
        max_steps: int = DEFAULT_AGENT_MAX_STEPS,
        max_total_tokens: int = DEFAULT_AGENT_MAX_TOKENS,
        loop_threshold: int = DEFAULT_LOOP_THRESHOLD,
        system_prompt: str | None = None,
    ) -> None:
        if max_steps < 1:
            raise ValueError("max_steps must be at least 1")
        if max_total_tokens < 1:
            raise ValueError("max_total_tokens must be at least 1")
        if loop_threshold < 2:
            raise ValueError("loop_threshold must be at least 2")

        self._llm = llm
        self._tool_executor = tool_executor
        self._max_steps = max_steps
        self._max_total_tokens = max_total_tokens
        self._loop_threshold = loop_threshold
        self._system_prompt = system_prompt

    async def run(
        self,
        goal: str,
        *,
        initial_state: AgentState | None = None,
        approved_call_id: str | None = None,
    ) -> AgentResult:
        """Execute a bounded ReAct loop until completion or a safety guardrail triggers."""
        if not goal.strip():
            raise ValueError("goal must not be blank")

        tools = await self._tool_executor.list_tools()
        tool_map = {spec.name: spec for spec in tools}

        messages, step_count, total_tokens, tool_history = self._init_state(goal, initial_state)

        if initial_state is not None and initial_state.pending_approval is not None:
            pending = initial_state.pending_approval
            if approved_call_id != pending.call_id:
                return self._build_result(
                    goal=goal,
                    stop_reason="awaiting_approval",
                    messages=messages,
                    step_count=step_count,
                    total_tokens=total_tokens,
                    tool_history=tool_history,
                    pending_approval=pending,
                )
            await self._execute_and_record(
                step=max(step_count, 1),
                call=ToolCallRequest(
                    call_id=pending.call_id,
                    tool_name=pending.tool_name,
                    arguments=pending.arguments,
                ),
                tool_map=tool_map,
                messages=messages,
                tool_history=tool_history,
            )

        while step_count < self._max_steps:
            if total_tokens >= self._max_total_tokens:
                return self._build_result(
                    goal=goal,
                    stop_reason="budget_exceeded",
                    messages=messages,
                    step_count=step_count,
                    total_tokens=total_tokens,
                    tool_history=tool_history,
                )

            step_count += 1
            response = await self._llm.complete(messages, tools)
            total_tokens += response.tokens_used
            if total_tokens > self._max_total_tokens:
                return self._build_result(
                    goal=goal,
                    stop_reason="budget_exceeded",
                    messages=messages,
                    step_count=step_count,
                    total_tokens=total_tokens,
                    tool_history=tool_history,
                )

            if not response.tool_calls:
                messages.append(AgentMessage(role="assistant", content=response.content))
                return self._build_result(
                    goal=goal,
                    stop_reason="completed",
                    final_answer=response.content,
                    messages=messages,
                    step_count=step_count,
                    total_tokens=total_tokens,
                    tool_history=tool_history,
                )

            messages.append(
                AgentMessage(
                    role="assistant",
                    content=response.content,
                    tool_calls=response.tool_calls,
                )
            )
            for call in response.tool_calls:
                if self._is_doom_loop(tool_history, call):
                    return self._build_result(
                        goal=goal,
                        stop_reason="loop_detected",
                        messages=messages,
                        step_count=step_count,
                        total_tokens=total_tokens,
                        tool_history=tool_history,
                    )

                spec = tool_map.get(call.tool_name)
                if spec is not None and spec.is_destructive and approved_call_id != call.call_id:
                    return self._build_result(
                        goal=goal,
                        stop_reason="awaiting_approval",
                        messages=messages,
                        step_count=step_count,
                        total_tokens=total_tokens,
                        tool_history=tool_history,
                        pending_approval=PendingApproval(
                            call_id=call.call_id,
                            tool_name=call.tool_name,
                            arguments=call.arguments,
                        ),
                    )

                await self._execute_and_record(
                    step=step_count,
                    call=call,
                    tool_map=tool_map,
                    messages=messages,
                    tool_history=tool_history,
                )

        return self._build_result(
            goal=goal,
            stop_reason="max_steps_reached",
            messages=messages,
            step_count=step_count,
            total_tokens=total_tokens,
            tool_history=tool_history,
        )

    def _init_state(
        self,
        goal: str,
        initial_state: AgentState | None,
    ) -> tuple[list[AgentMessage], int, int, list[ToolCallRecord]]:
        if initial_state is not None:
            return (
                list(initial_state.messages),
                initial_state.step_count,
                initial_state.total_tokens,
                list(initial_state.tool_history),
            )
        messages: list[AgentMessage] = []
        if self._system_prompt:
            messages.append(AgentMessage(role="system", content=self._system_prompt))
        messages.append(AgentMessage(role="user", content=goal))
        return messages, 0, 0, []

    def _is_doom_loop(
        self,
        tool_history: Sequence[ToolCallRecord],
        next_call: ToolCallRequest,
    ) -> bool:
        needed_prior = self._loop_threshold - 1
        if len(tool_history) < needed_prior:
            return False
        next_key = canonical_tool_call_key(next_call.tool_name, next_call.arguments)
        return all(
            canonical_tool_call_key(record.tool_name, record.arguments) == next_key
            for record in tool_history[-needed_prior:]
        )

    async def _execute_and_record(
        self,
        *,
        step: int,
        call: ToolCallRequest,
        tool_map: dict[str, ToolSpec],
        messages: list[AgentMessage],
        tool_history: list[ToolCallRecord],
    ) -> None:
        if call.tool_name not in tool_map:
            result = ToolResult(
                tool_name=call.tool_name,
                output=f"Unknown tool: {call.tool_name}",
                is_error=True,
            )
        else:
            result = await self._tool_executor.execute(call.tool_name, call.arguments)

        tool_history.append(
            ToolCallRecord(
                step=step,
                call_id=call.call_id,
                tool_name=call.tool_name,
                arguments=call.arguments,
                output=result.output,
                is_error=result.is_error,
            )
        )
        messages.append(
            AgentMessage(
                role="tool",
                content=result.output,
                tool_call_id=call.call_id,
                tool_name=call.tool_name,
            )
        )

    @staticmethod
    def _build_result(
        *,
        goal: str,
        stop_reason: StopReason,
        messages: Sequence[AgentMessage],
        step_count: int,
        total_tokens: int,
        tool_history: Sequence[ToolCallRecord],
        final_answer: str | None = None,
        pending_approval: PendingApproval | None = None,
    ) -> AgentResult:
        return AgentResult(
            goal=goal,
            stop_reason=stop_reason,
            final_answer=final_answer,
            messages=tuple(messages),
            step_count=step_count,
            total_tokens=total_tokens,
            tool_history=tuple(tool_history),
            pending_approval=pending_approval,
        )
