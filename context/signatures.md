# Codebase Signatures & Symbol Index

Quick-reference catalog of function and method signatures, arguments, and return types.

## [`backend/app/adapters/llm/client.py`](../backend/app/adapters/llm/client.py)

### Classes
- **`class LLMClientError`** (L19)
  *Base exception for OpenAI-compatible LLM transport errors.*
- **`class LLMNonRetryableError`** (L27)
  *Raised immediately for client/auth errors (400, 401, 403) without retrying.*
- **`class LLMTransientError`** (L31)
  *Raised when transient errors (429, 5xx, network/timeout) exhaust retries.*
- **`class LLMEmptyResponseError`** (L35)
  *Raised when the LLM returns None, empty, or malformed message content.*
- **`class LLMToolCall`** (L39)
  *Normalized tool call returned by an OpenAI-compatible chat completion.*
- **`class LLMCompletionResult`** (L49)
  *Normalized result and token/latency telemetry from a chat completion call.*
- **`class _BaseOpenAICompatibleClient`** (L62)
  *Shared async HTTP transport, headers, secret redaction, and bounded retries.*
- **`class OpenAICompatibleLLMClient`** (L157)
  *Async OpenAI-compatible HTTP client with timeouts, bounded retries, and safe telemetry.*
- **`class OpenAICompatibleEmbeddingAdapter`** (L418)
  *Implements EmbeddingPort via OpenAI-compatible POST /embeddings with bounded retries.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_parse_stream_line` | `_parse_stream_line(line: str) -> dict[str, Any] \| None` | L352 | 1 |
| `_extract_stream_delta` | `_extract_stream_delta(chunk: dict[str, Any]) -> str` | L368 | 1 |
| `_parse_tool_calls` | `_parse_tool_calls(raw_tool_calls: Any) -> list[LLMToolCall]` | L379 | 1 |
| `_extract_message` | `_extract_message(data: dict[str, Any]) -> tuple[str, list[LLMToolCall]]` | L398 | 1 |
| `_parse_embedding_vector` | `_parse_embedding_vector(item: Any) -> list[float]` | L483 | 1 |
| `_extract_embeddings` | `_extract_embeddings(data: dict[str, Any]) -> list[list[float]]` | L497 | 1 |
| `LLMClientError.__init__` | `__init__(self, message: str) -> None` | L22 | 2 |
| `_BaseOpenAICompatibleClient.__init__` | `__init__(self) -> None` | L65 | 3 |
| `_BaseOpenAICompatibleClient._build_headers` | `_build_headers(self) -> dict[str, str]` | L98 | 2 |
| `_BaseOpenAICompatibleClient._safe_error_message` | `_safe_error_message(self, text: str) -> str` | L106 | 2 |
| `_BaseOpenAICompatibleClient._post_json_with_retries` | `_post_json_with_retries(self, path: str, payload: dict[str, Any]) -> dict[str, Any]` | L109 | 2 |
| `OpenAICompatibleLLMClient.__init__` | `__init__(self) -> None` | L160 | 2 |
| `OpenAICompatibleLLMClient._build_payload` | `_build_payload(self, messages: Sequence[Mapping[str, Any]]) -> dict[str, Any]` | L189 | 2 |
| `OpenAICompatibleLLMClient._build_result` | `_build_result(self, data: dict[str, Any], started_at: float) -> LLMCompletionResult` | L215 | 1 |
| `OpenAICompatibleLLMClient.chat_completion` | `chat_completion(self, messages: Sequence[Mapping[str, Any]]) -> LLMCompletionResult` | L239 | 10 |
| `OpenAICompatibleLLMClient._consume_stream` | `_consume_stream(self, response: httpx2.Response, started_at: float) -> AsyncIterator[str]` | L264 | 1 |
| `OpenAICompatibleLLMClient.stream_chat_completion` | `stream_chat_completion(self, messages: Sequence[Mapping[str, Any]]) -> AsyncIterator[str]` | L300 | 3 |
| `OpenAICompatibleEmbeddingAdapter.__init__` | `__init__(self) -> None` | L421 | 2 |
| `OpenAICompatibleEmbeddingAdapter.embed_texts` | `embed_texts(self, texts: list[str]) -> list[list[float]]` | L450 | 7 |

### Types & Interfaces
- `type_alias _TRANSIENT_STATUS_CODES` (L15)
- `type_alias _NON_RETRYABLE_STATUS_CODES` (L16)

## [`backend/app/adapters/llm/personas.py`](../backend/app/adapters/llm/personas.py)

### Classes
- **`class OpenAICompatiblePersonaExtractorAdapter`** (L224)
  *Implements PersonaExtractorPort for Telegram chat exports with constrained decoding.*
- **`class OpenAICompatiblePersonaChatAdapter`** (L263)
  *Implements PersonaChatPort with bounded tool calling, constrained decoding, and grounding.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_normalize_strict_json_schema` | `_normalize_strict_json_schema(node: Any) -> None` | L35 | 1 |
| `_build_json_schema_response_format` | `_build_json_schema_response_format(schema_name: str, model_cls: type[BaseModel]) -> dict[str, Any]` | L50 | 3 |
| `_build_persona_tools` | `_build_persona_tools() -> list[dict[str, Any]]` | L67 | 1 |
| `_execute_tool_call` | `_execute_tool_call(dispatcher: PersonaToolDispatcher, persona_id: str, tool_call: LLMToolCall) -> tuple[str, bool, list[RetrievedFact]]` | L89 | 1 |
| `_run_tool_loop` | `_run_tool_loop() -> tuple[list[str], LLMCompletionResult \| None, list[RetrievedFact]]` | L108 | 2 |
| `_assistant_tool_call_message` | `_assistant_tool_call_message(result: LLMCompletionResult) -> dict[str, Any]` | L151 | 1 |
| `_complete_structured` | `_complete_structured() -> TModel` | L167 | 2 |
| `OpenAICompatiblePersonaExtractorAdapter.__init__` | `__init__(self, client: OpenAICompatibleLLMClient) -> None` | L227 | 3 |
| `OpenAICompatiblePersonaExtractorAdapter.extract_profile` | `extract_profile(self, chunks: list[RedactedChunk]) -> PersonaProfile` | L236 | 2 |
| `OpenAICompatiblePersonaChatAdapter.__init__` | `__init__(self, client: OpenAICompatibleLLMClient) -> None` | L266 | 3 |
| `OpenAICompatiblePersonaChatAdapter.generate_reply` | `generate_reply(self, profile: PersonaProfile, facts: list[RetrievedFact], user_message: str) -> PersonaReply` | L281 | 15 |
| `OpenAICompatiblePersonaChatAdapter.stream_reply` | `stream_reply(self, profile: PersonaProfile, facts: list[RetrievedFact], user_message: str) -> AsyncIterator[dict[str, Any]]` | L337 | 2 |

### Types & Interfaces
- `type_alias MAX_TOOL_ROUNDS` (L32)

## [`backend/app/cemetery/storage.py`](../backend/app/cemetery/storage.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `create_database` | `create_database(url: str) -> Engine` | L35 | 1 |
| `initialize` | `initialize(connection: Connection) -> None` | L39 | 2 |
| `grid_rows` | `grid_rows(connection: Connection) -> list[dict[str, int \| float]]` | L63 | 2 |
| `read_grid` | `read_grid(engine: Engine) -> list[dict[str, int \| float]]` | L70 | 1 |
| `update_grid` | `update_grid(engine: Engine, x: int, y: int, price: float) -> list[dict[str, int \| float]]` | L76 | 1 |
| `recalculate` | `recalculate(connection: Connection) -> None` | L88 | 2 |

## [`backend/app/cemetery/valuation.py`](../backend/app/cemetery/valuation.py)

### Classes
- **`class Anchor`** (L6)
- **`class Contribution`** (L13)
- **`class Valuation`** (L19)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `value_plot` | `value_plot(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L25 | 29 |

## [`backend/app/core/config.py`](../backend/app/core/config.py)

### Classes
- **`class AppSettings`** (L11)
  *Application settings with masked secrets in repr, logs, and validation errors.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `load_settings` | `load_settings() -> AppSettings` | L23 | 4 |
| `redact_secrets` | `redact_secrets(text: str, secrets: Sequence[str \| SecretStr \| None]) -> str` | L40 | 3 |

### Types & Interfaces
- `type_alias DEFAULT_LLM_BASE_URL` (L6)
- `type_alias DEFAULT_LLM_MODEL` (L7)
- `type_alias DEFAULT_LLM_TIMEOUT_SECONDS` (L8)

## [`backend/app/main.py`](../backend/app/main.py)

### Classes
- **`class PlotUpdate`** (L14)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_configure_app_logging` | `_configure_app_logging() -> None` | L20 | 1 |
| `create_app` | `create_app(database_url: str \| None) -> FastAPI` | L29 | 34 |

## [`backend/app/personas/application.py`](../backend/app/personas/application.py)

### Classes
- **`class PersonaStructuredOutputError`** (L34)
  *Raised when LLM output fails structured schema or domain validation after retries.*
- **`class PersonaProfile`** (L38)
  *Strict structured persona style and boundaries extracted from Telegram chat archives.*
- **`class Citation`** (L62)
  *Exact source chunk reference and verbatim quote supporting a persona reply.*
- **`class PersonaReply`** (L78)
  *Strict grounded persona reply returned by a chat adapter.*
- **`class PersonaExtractorPort`** (L146)
  *Extracts structured persona style and boundaries from PII-redacted chunks.*
- **`class EmbeddingPort`** (L152)
  *Generates vector embeddings for redacted text chunks and queries.*
- **`class RetrieverPort`** (L164)
  *Indexes and retrieves persona-scoped biographical facts via Hybrid RAG.*
- **`class ArchiveIndexingReport`** (L202)
  *Summary of an idempotent archive indexing run.*
- **`class PersonaArchiveIndexer`** (L213)
  *Idempotent ingestion pipeline: PII scrub -> Q&A chunking -> embed diff -> upsert -> prune.*
- **`class PersonaChatPort`** (L279)
  *Generates a grounded persona reply given profile, retrieved facts, and query.*
- **`class JudgeEvaluatorPort`** (L290)
  *Evaluates persona grounding and boundary adherence for Week 4 evals.*
- **`class PersonaReaction`** (L302)
  *Emotional reaction or behavioral example scoped to a single persona.*
- **`class PersonaMemoryPort`** (L313)
  *Searches biographical facts strictly scoped to a single persona.*
- **`class PersonaReactionsPort`** (L324)
  *Searches emotional reactions and behavioral examples scoped to a single persona.*
- **`class PersonaToolDispatcher`** (L335)
  *Validates, dispatches, scopes, and truncates read-only persona tool calls.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `validate_persona_reply_grounding` | `validate_persona_reply_grounding(reply: PersonaReply, facts: list[RetrievedFact]) -> PersonaReply` | L121 | 4 |
| `PersonaProfile._tone_not_blank` | `_tone_not_blank(cls, value: str) -> str` | L49 | 0 |
| `PersonaProfile._items_not_blank` | `_items_not_blank(cls, values: list[str]) -> list[str]` | L56 | 0 |
| `Citation._quote_not_blank` | `_quote_not_blank(cls, value: str) -> str` | L72 | 0 |
| `PersonaReply._accept_answer_alias` | `_accept_answer_alias(cls, data: Any) -> Any` | L91 | 0 |
| `PersonaReply._text_not_blank` | `_text_not_blank(cls, value: str) -> str` | L100 | 0 |
| `PersonaReply._sync_cited_fact_ids` | `_sync_cited_fact_ids(self) -> 'PersonaReply'` | L106 | 0 |
| `PersonaReply.answer` | `answer(self) -> str` | L116 | 0 |
| `PersonaExtractorPort.extract_profile` | `extract_profile(self, chunks: list[RedactedChunk]) -> PersonaProfile` | L149 | 2 |
| `EmbeddingPort.embed_texts` | `embed_texts(self, texts: list[str]) -> list[list[float]]` | L161 | 7 |
| `RetrieverPort.get_indexed_hashes` | `get_indexed_hashes(self, persona_id: str, visibility: VisibilityCircle \| None) -> dict[str, str]` | L172 | 5 |
| `RetrieverPort.index_facts` | `index_facts(self, facts: list[IndexedFactDocument]) -> None` | L180 | 7 |
| `RetrieverPort.delete_stale_facts` | `delete_stale_facts(self, persona_id: str, active_fact_ids: Sequence[str], visibility: VisibilityCircle \| None) -> int` | L184 | 2 |
| `RetrieverPort.search_hybrid` | `search_hybrid(self, query: HybridSearchQuery, query_embedding: Sequence[float]) -> list[RetrievedFact]` | L193 | 6 |
| `PersonaArchiveIndexer.__init__` | `__init__(self, embedder: EmbeddingPort, retriever: RetrieverPort) -> None` | L216 | 3 |
| `PersonaArchiveIndexer.index_archive` | `index_archive(self, archive: ArchiveIngestInput) -> ArchiveIndexingReport` | L229 | 4 |
| `PersonaChatPort.generate_reply` | `generate_reply(self, profile: PersonaProfile, facts: list[RetrievedFact], user_message: str) -> PersonaReply` | L282 | 15 |
| `JudgeEvaluatorPort.evaluate_reply` | `evaluate_reply(self, profile: PersonaProfile, facts: list[RetrievedFact], user_message: str, reply: PersonaReply) -> float` | L293 | 2 |
| `PersonaMemoryPort.search_persona_memory` | `search_persona_memory(self, persona_id: str, query: str, limit: int) -> list[RetrievedFact]` | L316 | 1 |
| `PersonaReactionsPort.search_persona_reactions` | `search_persona_reactions(self, persona_id: str, situation: str, limit: int) -> list[PersonaReaction]` | L327 | 1 |
| `PersonaToolDispatcher.__init__` | `__init__(self, memory_port: PersonaMemoryPort, reactions_port: PersonaReactionsPort, max_output_chars: int) -> None` | L338 | 3 |
| `PersonaToolDispatcher.dispatch` | `dispatch(self, persona_id: str, tool_name: str, raw_args: dict[str, Any]) -> str` | L348 | 4 |
| `PersonaToolDispatcher.dispatch_with_facts` | `dispatch_with_facts(self, persona_id: str, tool_name: str, raw_args: dict[str, Any]) -> tuple[str, list[RetrievedFact]]` | L358 | 2 |
| `PersonaToolDispatcher._serialize_facts` | `_serialize_facts(persona_id: str, facts: list[RetrievedFact]) -> str` | L389 | 1 |
| `PersonaToolDispatcher._serialize_reactions` | `_serialize_reactions(persona_id: str, reactions: list[PersonaReaction]) -> str` | L404 | 1 |

### Types & Interfaces
- `type_alias MAX_PROFILE_NOTES` (L27)
- `type_alias MAX_PROFILE_BOUNDARIES` (L28)
- `type_alias MAX_REPLY_CHARS` (L29)

## [`backend/app/personas/domain.py`](../backend/app/personas/domain.py)

### Classes
- **`class RawChatMessage`** (L87)
  *Single untrusted chat message from an exported Telegram/WhatsApp archive.*
- **`class ArchiveIngestInput`** (L98)
  *Bounded archive payload for the ingestion/parser pipeline (LLM10).*
- **`class RedactedChunk`** (L108)
  *PII-scrubbed chunk safe for embedding and LLM extraction (LLM02).*
- **`class PersonaChatQuery`** (L121)
  *Bounded user query for the Persona Clone Agent (LLM10).*
- **`class RetrievedFact`** (L130)
  *Biographical fact retrieved from Hybrid RAG, scoped to a single persona.*
- **`class HybridSearchQuery`** (L142)
  *Validated query contract for persona-scoped Hybrid RAG retrieval.*
- **`class IndexedFactDocument`** (L168)
  *PII-scrubbed biographical fact paired with its vector embedding for RAG indexing.*
- **`class RankedFactCandidate`** (L188)
  *Single-channel retrieval candidate (vector or full-text) with 1-based rank.*
- **`class ChunkedArchiveFact`** (L246)
  *Session- and Q&A-grouped archive chunk ready for embedding and idempotent indexing.*
- **`class IsolatedPromptContext`** (L397)
  *Prompt payload with system instructions separated from neutralized untrusted data (LLM01).*
- **`class _TelegramTextEntity`** (L435)
  *Rich-text entity fragment inside a Telegram Desktop message `text` array.*
- **`class _TelegramMessageEntry`** (L443)
  *Typed boundary model for a single `type == "message"` Telegram Desktop entry.*
- **`class _TelegramExportRoot`** (L456)
  *Typed boundary model for the top-level Telegram Desktop `result.json` payload.*
- **`class SearchPersonaMemoryArgs`** (L581)
  *Strict validated arguments for the read-only search_persona_memory tool.*
- **`class SearchPersonaReactionsArgs`** (L590)
  *Strict validated arguments for the read-only search_persona_reactions tool.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_validate_persona_id` | `_validate_persona_id(value: str) -> str` | L52 | 0 |
| `_require_non_blank` | `_require_non_blank(value: str) -> str` | L59 | 0 |
| `_validate_rrf_bounds` | `_validate_rrf_bounds(limit: int, rrf_k: int) -> None` | L200 | 1 |
| `fuse_hybrid_rankings` | `fuse_hybrid_rankings() -> list[RetrievedFact]` | L208 | 4 |
| `_is_question_message` | `_is_question_message(text: str) -> bool` | L259 | 2 |
| `_build_chunk_header` | `_build_chunk_header(messages: Sequence[RedactedChunk]) -> str` | L264 | 1 |
| `_finalize_chunk` | `_finalize_chunk(messages: Sequence[RedactedChunk]) -> ChunkedArchiveFact` | L277 | 1 |
| `_validate_chunk_batch` | `_validate_chunk_batch(chunks: Sequence[RedactedChunk]) -> None` | L298 | 1 |
| `_exceeds_session_gap` | `_exceeds_session_gap(prev: RedactedChunk, curr: RedactedChunk, gap_seconds: int) -> bool` | L319 | 1 |
| `_should_flush_chunk` | `_should_flush_chunk(current: Sequence[RedactedChunk], current_chars: int, has_non_question: bool, msg: RedactedChunk, msg_line_len: int) -> bool` | L326 | 1 |
| `chunk_redacted_messages` | `chunk_redacted_messages(chunks: Sequence[RedactedChunk]) -> list[ChunkedArchiveFact]` | L346 | 3 |
| `scrub_pii` | `scrub_pii(text: str) -> str` | L407 | 7 |
| `neutralize_untrusted_text` | `neutralize_untrusted_text(text: str) -> str` | L415 | 6 |
| `redact_archive_messages` | `redact_archive_messages(archive: ArchiveIngestInput) -> list[RedactedChunk]` | L420 | 5 |
| `_load_telegram_root` | `_load_telegram_root(payload: Mapping[str, Any] \| str \| bytes) -> _TelegramExportRoot` | L462 | 1 |
| `_flatten_telegram_text` | `_flatten_telegram_text(raw_text: str \| list[str \| _TelegramTextEntity]) -> str` | L469 | 1 |
| `_parse_telegram_speaker` | `_parse_telegram_speaker(item: _TelegramMessageEntry, message_id: str) -> str` | L476 | 1 |
| `_parse_telegram_timestamp` | `_parse_telegram_timestamp(raw_date: str \| None) -> datetime \| None` | L486 | 1 |
| `_parse_telegram_message_entry` | `_parse_telegram_message_entry(entry: Mapping[str, Any]) -> RawChatMessage \| None` | L494 | 1 |
| `parse_telegram_export` | `parse_telegram_export(payload: Mapping[str, Any] \| str \| bytes) -> ArchiveIngestInput` | L513 | 5 |
| `build_isolated_prompt_context` | `build_isolated_prompt_context(query: PersonaChatQuery, facts: list[RetrievedFact]) -> IsolatedPromptContext` | L533 | 7 |
| `_validate_safe_tool_text` | `_validate_safe_tool_text(value: str) -> str` | L561 | 0 |
| `validate_allowed_tool_name` | `validate_allowed_tool_name(tool_name: str) -> str` | L607 | 2 |
| `validate_tool_arguments` | `validate_tool_arguments(tool_name: str, raw_args: dict[str, Any]) -> PersonaToolArgs` | L614 | 2 |
| `truncate_tool_output` | `truncate_tool_output(output: str, max_chars: int) -> str` | L621 | 2 |
| `HybridSearchQuery._normalize_allowed_visibilities` | `_normalize_allowed_visibilities(cls, value: Any) -> Any` | L158 | 0 |
| `IndexedFactDocument._finite_embedding` | `_finite_embedding(cls, value: tuple[float, ...]) -> tuple[float, ...]` | L182 | 0 |

### Types & Interfaces
- `type_alias MAX_ARCHIVE_MESSAGES` (L10)
- `type_alias MAX_TELEGRAM_RAW_MESSAGES` (L11)
- `type_alias MAX_MESSAGE_CHARS` (L12)
- `type_alias MAX_CHAT_QUERY_CHARS` (L13)
- `type_alias MAX_RETRIEVED_FACTS` (L14)
- `type_alias MAX_TOOL_QUERY_CHARS` (L15)
- `type_alias MAX_TOOL_LIMIT` (L16)
- `type_alias DEFAULT_TOOL_LIMIT` (L17)
- `type_alias MAX_TOOL_OUTPUT_CHARS` (L18)
- `type_alias TOOL_OUTPUT_TRUNCATION_MARKER` (L19)
- `type_alias DEFAULT_RRF_K` (L20)
- `type_alias MAX_RRF_K` (L21)
- `type_alias DEFAULT_SESSION_GAP_SECONDS` (L22)
- `type_alias DEFAULT_CHUNK_MAX_CHARS` (L23)
- `type_alias _DELIMITER_TAG_RE` (L44)
- `type_alias _SAFE_FACT_ID_RE` (L48)
- `type_alias _SAFE_PERSONA_ID_RE` (L49)

## [`backend/app/personas/infrastructure.py`](../backend/app/personas/infrastructure.py)

### Classes
- **`class FakePersonaExtractorAdapter`** (L24)
  *Deterministic in-memory extractor adapter for offline tests.*
- **`class FakeEmbeddingAdapter`** (L40)
  *Deterministic in-memory embedding adapter for offline tests.*
- **`class FakePersonaChatAdapter`** (L47)
  *Deterministic in-memory chat adapter for offline tests.*
- **`class FakeJudgeEvaluatorAdapter`** (L96)
  *Deterministic in-memory judge evaluator for offline tests.*
- **`class FakePersonaMemoryAdapter`** (L122)
  *Deterministic in-memory biographical memory adapter for offline tests.*
- **`class FakePersonaReactionsAdapter`** (L144)
  *Deterministic in-memory behavioral reaction adapter for offline tests.*
- **`class FakeRetrieverAdapter`** (L192)
  *Deterministic in-memory Hybrid RAG adapter for offline tests.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_token_overlap_score` | `_token_overlap_score(query: str, text: str) -> int` | L115 | 3 |
| `_cosine_similarity` | `_cosine_similarity(left: Sequence[float], right: Sequence[float]) -> float` | L166 | 1 |
| `_to_ranked_candidates` | `_to_ranked_candidates(docs: Sequence[IndexedFactDocument]) -> list[RankedFactCandidate]` | L178 | 1 |
| `FakePersonaExtractorAdapter.__init__` | `__init__(self, tone: str) -> None` | L27 | 3 |
| `FakePersonaExtractorAdapter.extract_profile` | `extract_profile(self, chunks: list[RedactedChunk]) -> PersonaProfile` | L30 | 2 |
| `FakeEmbeddingAdapter.embed_texts` | `embed_texts(self, texts: list[str]) -> list[list[float]]` | L43 | 7 |
| `FakePersonaChatAdapter.__init__` | `__init__(self) -> None` | L50 | 3 |
| `FakePersonaChatAdapter.generate_reply` | `generate_reply(self, profile: PersonaProfile, facts: list[RetrievedFact], user_message: str) -> PersonaReply` | L53 | 15 |
| `FakeJudgeEvaluatorAdapter.evaluate_reply` | `evaluate_reply(self, profile: PersonaProfile, facts: list[RetrievedFact], user_message: str, reply: PersonaReply) -> float` | L99 | 2 |
| `FakePersonaMemoryAdapter.__init__` | `__init__(self, facts: list[RetrievedFact] \| None) -> None` | L125 | 3 |
| `FakePersonaMemoryAdapter.search_persona_memory` | `search_persona_memory(self, persona_id: str, query: str, limit: int) -> list[RetrievedFact]` | L128 | 1 |
| `FakePersonaReactionsAdapter.__init__` | `__init__(self, reactions: list[PersonaReaction] \| None) -> None` | L147 | 3 |
| `FakePersonaReactionsAdapter.search_persona_reactions` | `search_persona_reactions(self, persona_id: str, situation: str, limit: int) -> list[PersonaReaction]` | L150 | 1 |
| `FakeRetrieverAdapter.__init__` | `__init__(self) -> None` | L195 | 3 |
| `FakeRetrieverAdapter.get_indexed_hashes` | `get_indexed_hashes(self, persona_id: str, visibility: VisibilityCircle \| None) -> dict[str, str]` | L198 | 5 |
| `FakeRetrieverAdapter.index_facts` | `index_facts(self, facts: list[IndexedFactDocument]) -> None` | L210 | 7 |
| `FakeRetrieverAdapter.delete_stale_facts` | `delete_stale_facts(self, persona_id: str, active_fact_ids: Sequence[str], visibility: VisibilityCircle \| None) -> int` | L222 | 2 |
| `FakeRetrieverAdapter.search_hybrid` | `search_hybrid(self, query: HybridSearchQuery, query_embedding: Sequence[float]) -> list[RetrievedFact]` | L240 | 6 |

## [`backend/app/personas/postgres_rag.py`](../backend/app/personas/postgres_rag.py)

### Classes
- **`class PostgresHybridRetrieverAdapter`** (L70)
  *PostgreSQL + pgvector + tsvector Hybrid RAG adapter using Reciprocal Rank Fusion.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `build_fts_or_query` | `build_fts_or_query(query_text: str) -> str` | L24 | 2 |
| `_format_vector_literal` | `_format_vector_literal(embedding: Sequence[float], expected_dim: int) -> str` | L57 | 3 |
| `PostgresHybridRetrieverAdapter.__init__` | `__init__(self, engine: Engine) -> None` | L73 | 3 |
| `PostgresHybridRetrieverAdapter._ensure_initialized` | `_ensure_initialized(self, connection: Connection) -> None` | L81 | 4 |
| `PostgresHybridRetrieverAdapter.initialize_sync` | `initialize_sync(self, connection: Connection) -> None` | L89 | 1 |
| `PostgresHybridRetrieverAdapter._get_indexed_hashes_sync` | `_get_indexed_hashes_sync(self, persona_id: str, visibility: VisibilityCircle \| None) -> dict[str, str]` | L147 | 0 |
| `PostgresHybridRetrieverAdapter._index_facts_sync` | `_index_facts_sync(self, facts: list[IndexedFactDocument]) -> None` | L162 | 0 |
| `PostgresHybridRetrieverAdapter._delete_stale_facts_sync` | `_delete_stale_facts_sync(self, persona_id: str, active_fact_ids: Sequence[str], visibility: VisibilityCircle \| None) -> int` | L190 | 0 |
| `PostgresHybridRetrieverAdapter._search_hybrid_sync` | `_search_hybrid_sync(self, query: HybridSearchQuery, query_embedding: Sequence[float]) -> list[RetrievedFact]` | L209 | 0 |
| `PostgresHybridRetrieverAdapter.get_indexed_hashes` | `get_indexed_hashes(self, persona_id: str, visibility: VisibilityCircle \| None) -> dict[str, str]` | L282 | 5 |
| `PostgresHybridRetrieverAdapter.index_facts` | `index_facts(self, facts: list[IndexedFactDocument]) -> None` | L290 | 7 |
| `PostgresHybridRetrieverAdapter.delete_stale_facts` | `delete_stale_facts(self, persona_id: str, active_fact_ids: Sequence[str], visibility: VisibilityCircle \| None) -> int` | L294 | 2 |
| `PostgresHybridRetrieverAdapter.search_hybrid` | `search_hybrid(self, query: HybridSearchQuery, query_embedding: Sequence[float]) -> list[RetrievedFact]` | L308 | 6 |

### Types & Interfaces
- `type_alias _SCHEMA_LOCK_ID` (L19)
- `type_alias DEFAULT_EMBEDDING_DIM` (L20)
- `type_alias MAX_FTS_QUERY_TOKENS` (L21)

## [`backend/app/personas/router.py`](../backend/app/personas/router.py)

### Classes
- **`class PersonaChatStreamRequest`** (L38)
  *Request body for streaming persona chat.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `get_persona_chat_port` | `get_persona_chat_port() -> PersonaChatPort` | L46 | 1 |
| `_format_sse` | `_format_sse(payload: dict[str, Any]) -> str` | L64 | 1 |
| `_chunk_text` | `_chunk_text(text: str, chunk_size: int) -> list[str]` | L69 | 1 |
| `_sanitize_error_detail` | `_sanitize_error_detail(exc: Exception) -> str` | L74 | 1 |
| `stream_persona_chat` | `stream_persona_chat(persona_id: str, body: PersonaChatStreamRequest, chat_port: Annotated[PersonaChatPort, Depends(get_persona_chat_port)]) -> StreamingResponse` | L80 | 0 |

### Types & Interfaces
- `type_alias _DEFAULT_PROFILE` (L31)

## [`backend/mutants/app/cemetery/valuation.py`](../backend/mutants/app/cemetery/valuation.py)

### Classes
- **`class Anchor`** (L10)
- **`class Contribution`** (L17)
- **`class Valuation`** (L23)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `value_plot` | `value_plot(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L31 | 29 |
| `x_value_plot__mutmut_orig` | `x_value_plot__mutmut_orig(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L58 | 0 |
| `x_value_plot__mutmut_1` | `x_value_plot__mutmut_1(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L85 | 0 |
| `x_value_plot__mutmut_2` | `x_value_plot__mutmut_2(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L112 | 0 |
| `x_value_plot__mutmut_3` | `x_value_plot__mutmut_3(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L139 | 0 |
| `x_value_plot__mutmut_4` | `x_value_plot__mutmut_4(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L166 | 0 |
| `x_value_plot__mutmut_5` | `x_value_plot__mutmut_5(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L193 | 0 |
| `x_value_plot__mutmut_6` | `x_value_plot__mutmut_6(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L220 | 0 |
| `x_value_plot__mutmut_7` | `x_value_plot__mutmut_7(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L247 | 0 |
| `x_value_plot__mutmut_8` | `x_value_plot__mutmut_8(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L274 | 0 |
| `x_value_plot__mutmut_9` | `x_value_plot__mutmut_9(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L301 | 0 |
| `x_value_plot__mutmut_10` | `x_value_plot__mutmut_10(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L328 | 0 |
| `x_value_plot__mutmut_11` | `x_value_plot__mutmut_11(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L355 | 0 |
| `x_value_plot__mutmut_12` | `x_value_plot__mutmut_12(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L382 | 0 |
| `x_value_plot__mutmut_13` | `x_value_plot__mutmut_13(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L409 | 0 |
| `x_value_plot__mutmut_14` | `x_value_plot__mutmut_14(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L436 | 0 |
| `x_value_plot__mutmut_15` | `x_value_plot__mutmut_15(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L463 | 0 |
| `x_value_plot__mutmut_16` | `x_value_plot__mutmut_16(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L490 | 0 |
| `x_value_plot__mutmut_17` | `x_value_plot__mutmut_17(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L517 | 0 |
| `x_value_plot__mutmut_18` | `x_value_plot__mutmut_18(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L544 | 0 |
| `x_value_plot__mutmut_19` | `x_value_plot__mutmut_19(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L571 | 0 |
| `x_value_plot__mutmut_20` | `x_value_plot__mutmut_20(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L598 | 0 |
| `x_value_plot__mutmut_21` | `x_value_plot__mutmut_21(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L625 | 0 |
| `x_value_plot__mutmut_22` | `x_value_plot__mutmut_22(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L652 | 0 |
| `x_value_plot__mutmut_23` | `x_value_plot__mutmut_23(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L679 | 0 |
| `x_value_plot__mutmut_24` | `x_value_plot__mutmut_24(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L706 | 0 |
| `x_value_plot__mutmut_25` | `x_value_plot__mutmut_25(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L733 | 0 |
| `x_value_plot__mutmut_26` | `x_value_plot__mutmut_26(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L760 | 0 |
| `x_value_plot__mutmut_27` | `x_value_plot__mutmut_27(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L787 | 0 |
| `x_value_plot__mutmut_28` | `x_value_plot__mutmut_28(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L814 | 0 |
| `x_value_plot__mutmut_29` | `x_value_plot__mutmut_29(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L841 | 0 |
| `x_value_plot__mutmut_30` | `x_value_plot__mutmut_30(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L868 | 0 |
| `x_value_plot__mutmut_31` | `x_value_plot__mutmut_31(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L895 | 0 |
| `x_value_plot__mutmut_32` | `x_value_plot__mutmut_32(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L922 | 0 |
| `x_value_plot__mutmut_33` | `x_value_plot__mutmut_33(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L949 | 0 |
| `x_value_plot__mutmut_34` | `x_value_plot__mutmut_34(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L976 | 0 |
| `x_value_plot__mutmut_35` | `x_value_plot__mutmut_35(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1003 | 0 |
| `x_value_plot__mutmut_36` | `x_value_plot__mutmut_36(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1030 | 0 |
| `x_value_plot__mutmut_37` | `x_value_plot__mutmut_37(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1057 | 0 |
| `x_value_plot__mutmut_38` | `x_value_plot__mutmut_38(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1084 | 0 |
| `x_value_plot__mutmut_39` | `x_value_plot__mutmut_39(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1111 | 0 |
| `x_value_plot__mutmut_40` | `x_value_plot__mutmut_40(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1138 | 0 |
| `x_value_plot__mutmut_41` | `x_value_plot__mutmut_41(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1165 | 0 |
| `x_value_plot__mutmut_42` | `x_value_plot__mutmut_42(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1192 | 0 |
| `x_value_plot__mutmut_43` | `x_value_plot__mutmut_43(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1219 | 0 |
| `x_value_plot__mutmut_44` | `x_value_plot__mutmut_44(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1246 | 0 |
| `x_value_plot__mutmut_45` | `x_value_plot__mutmut_45(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1273 | 0 |
| `x_value_plot__mutmut_46` | `x_value_plot__mutmut_46(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1300 | 0 |
| `x_value_plot__mutmut_47` | `x_value_plot__mutmut_47(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1327 | 0 |
| `x_value_plot__mutmut_48` | `x_value_plot__mutmut_48(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1354 | 0 |
| `x_value_plot__mutmut_49` | `x_value_plot__mutmut_49(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1381 | 0 |
| `x_value_plot__mutmut_50` | `x_value_plot__mutmut_50(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1408 | 0 |
| `x_value_plot__mutmut_51` | `x_value_plot__mutmut_51(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1435 | 0 |
| `x_value_plot__mutmut_52` | `x_value_plot__mutmut_52(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1462 | 0 |
| `x_value_plot__mutmut_53` | `x_value_plot__mutmut_53(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1489 | 0 |
| `x_value_plot__mutmut_54` | `x_value_plot__mutmut_54(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1516 | 0 |
| `x_value_plot__mutmut_55` | `x_value_plot__mutmut_55(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1543 | 0 |
| `x_value_plot__mutmut_56` | `x_value_plot__mutmut_56(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1570 | 0 |
| `x_value_plot__mutmut_57` | `x_value_plot__mutmut_57(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1597 | 0 |
| `x_value_plot__mutmut_58` | `x_value_plot__mutmut_58(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1624 | 0 |
| `x_value_plot__mutmut_59` | `x_value_plot__mutmut_59(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1651 | 0 |
| `x_value_plot__mutmut_60` | `x_value_plot__mutmut_60(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1678 | 0 |
| `x_value_plot__mutmut_61` | `x_value_plot__mutmut_61(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1705 | 0 |
| `x_value_plot__mutmut_62` | `x_value_plot__mutmut_62(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1732 | 0 |
| `x_value_plot__mutmut_63` | `x_value_plot__mutmut_63(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1759 | 0 |
| `x_value_plot__mutmut_64` | `x_value_plot__mutmut_64(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1786 | 0 |
| `x_value_plot__mutmut_65` | `x_value_plot__mutmut_65(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1813 | 0 |
| `x_value_plot__mutmut_66` | `x_value_plot__mutmut_66(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1840 | 0 |
| `x_value_plot__mutmut_67` | `x_value_plot__mutmut_67(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1867 | 0 |
| `x_value_plot__mutmut_68` | `x_value_plot__mutmut_68(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1894 | 0 |
| `x_value_plot__mutmut_69` | `x_value_plot__mutmut_69(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1921 | 0 |
| `x_value_plot__mutmut_70` | `x_value_plot__mutmut_70(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1948 | 0 |
| `x_value_plot__mutmut_71` | `x_value_plot__mutmut_71(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1975 | 0 |
| `x_value_plot__mutmut_72` | `x_value_plot__mutmut_72(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L2002 | 0 |
| `x_value_plot__mutmut_73` | `x_value_plot__mutmut_73(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L2029 | 0 |
| `x_value_plot__mutmut_74` | `x_value_plot__mutmut_74(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L2056 | 0 |

## [`backend/mutants/tests/test_cemetery.py`](../backend/mutants/tests/test_cemetery.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_fresh_grid_is_created_once_and_survives_restart` | `test_fresh_grid_is_created_once_and_survives_restart(tmp_path: Path) -> None` | L15 | 0 |
| `test_existing_larger_grid_preserves_hidden_plots_without_their_influence` | `test_existing_larger_grid_preserves_hidden_plots_without_their_influence(tmp_path: Path) -> None` | L31 | 0 |
| `test_storage_failure_returns_service_unavailable` | `test_storage_failure_returns_service_unavailable(tmp_path: Path) -> None` | L57 | 0 |
| `test_concurrent_first_requests_initialize_postgres_once` | `test_concurrent_first_requests_initialize_postgres_once() -> None` | L69 | 0 |
| `test_edit_recalculates_grid_and_survives_restart` | `test_edit_recalculates_grid_and_survives_restart(tmp_path: Path) -> None` | L85 | 0 |
| `test_edit_adds_and_replaces_contributions` | `test_edit_adds_and_replaces_contributions(tmp_path: Path) -> None` | L99 | 0 |
| `test_invalid_edit_preserves_grid` | `test_invalid_edit_preserves_grid(tmp_path: Path, payload: dict[str, object]) -> None` | L120 | 0 |
| `test_failed_calculation_rolls_back_all_changes` | `test_failed_calculation_rolls_back_all_changes(tmp_path: Path) -> None` | L127 | 0 |
| `test_update_storage_failure_returns_service_unavailable` | `test_update_storage_failure_returns_service_unavailable(tmp_path: Path) -> None` | L138 | 0 |
| `test_postgres_concurrent_edits_preserve_both_anchors` | `test_postgres_concurrent_edits_preserve_both_anchors() -> None` | L147 | 0 |
| `test_nonfinite_price_is_rejected` | `test_nonfinite_price_is_rejected(tmp_path: Path) -> None` | L168 | 0 |
| `dirty_client` | `dirty_client(tmp_path_factory: pytest.TempPathFactory) -> TestClient` | L187 | 0 |
| `test_property_dirty_field_values_are_rejected` | `test_property_dirty_field_values_are_rejected(dirty_client: TestClient, payload: dict[str, object]) -> None` | L200 | 0 |
| `test_property_dirty_raw_bodies_are_rejected` | `test_property_dirty_raw_bodies_are_rejected(dirty_client: TestClient, raw_body: str \| bytes) -> None` | L219 | 0 |

## [`backend/mutants/tests/test_health.py`](../backend/mutants/tests/test_health.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_health_returns_ok` | `test_health_returns_ok() -> None` | L6 | 0 |

## [`backend/mutants/tests/test_main.py`](../backend/mutants/tests/test_main.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_root_returns_hello_world` | `test_root_returns_hello_world() -> None` | L6 | 0 |

## [`backend/mutants/tests/test_valuation.py`](../backend/mutants/tests/test_valuation.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_values_plot_with_ordered_anchor_breakdown` | `test_values_plot_with_ordered_anchor_breakdown() -> None` | L10 | 0 |
| `test_empty_and_zero_weight_anchors` | `test_empty_and_zero_weight_anchors() -> None` | L23 | 0 |
| `test_rejects_invalid_inputs_and_nonfinite_results` | `test_rejects_invalid_inputs_and_nonfinite_results(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> None` | L49 | 0 |
| `test_property_bounds_and_structure` | `test_property_bounds_and_structure(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> None` | L70 | 0 |
| `test_property_translation_invariance` | `test_property_translation_invariance(plot: tuple[float, float], shift: tuple[float, float], base_price: float, anchors: list[Anchor]) -> None` | L96 | 0 |
| `test_property_rotation_and_reflection_invariance` | `test_property_rotation_and_reflection_invariance(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> None` | L120 | 0 |
| `test_property_monotonic_in_weight` | `test_property_monotonic_in_weight(plot: tuple[float, float], base_price: float, pos: tuple[float, float], w1: float, w2: float, decay: float, rest: list[Anchor]) -> None` | L150 | 0 |
| `test_property_monotonic_in_decay` | `test_property_monotonic_in_decay(plot: tuple[float, float], base_price: float, pos: tuple[float, float], weight: float, d1: float, d2: float, rest: list[Anchor]) -> None` | L177 | 0 |
| `test_property_monotonic_in_distance` | `test_property_monotonic_in_distance(p1: tuple[float, float], p2: tuple[float, float], base_price: float, anchor: Anchor) -> None` | L196 | 0 |
| `test_property_rejects_nonfinite_plot` | `test_property_rejects_nonfinite_plot(bad_plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> None` | L221 | 0 |
| `test_property_rejects_invalid_base_price` | `test_property_rejects_invalid_base_price(plot: tuple[float, float], bad_base_price: float, anchors: list[Anchor]) -> None` | L237 | 0 |
| `test_property_rejects_invalid_anchor` | `test_property_rejects_invalid_anchor(plot: tuple[float, float], base_price: float, bad_anchor: Anchor) -> None` | L281 | 0 |
| `test_property_subnormal_and_tiny_decay_underflows_safely` | `test_property_subnormal_and_tiny_decay_underflows_safely(plot: tuple[float, float], base_price: float, pos: tuple[float, float], weight: float, decay: float) -> None` | L294 | 0 |
| `test_normalizes_negative_zero_to_positive_zero` | `test_normalizes_negative_zero_to_positive_zero() -> None` | L308 | 0 |

## [`backend/scripts/demo_hybrid_rag_live.py`](../backend/scripts/demo_hybrid_rag_live.py)

### Classes
- **`class CircleIndexSummary`** (L57)
  *Summary of one indexed archive slice.*
- **`class DemoVerificationResult`** (L66)
  *Structured output and formatted Markdown log from a Hybrid RAG verification run.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_as_visibility` | `_as_visibility(raw: str) -> VisibilityCircle` | L78 | 1 |
| `load_archive_specs` | `load_archive_specs(archive_path: Path) -> list[ArchiveIngestInput]` | L85 | 1 |
| `_format_hits_section` | `_format_hits_section(title: str, hits: Sequence[RetrievedFact]) -> list[str]` | L119 | 1 |
| `_format_reply_section` | `_format_reply_section(title: str, reply: PersonaReply) -> list[str]` | L135 | 1 |
| `_build_markdown_report` | `_build_markdown_report() -> str` | L152 | 1 |
| `run_hybrid_rag_demo` | `run_hybrid_rag_demo() -> DemoVerificationResult` | L199 | 2 |
| `_parse_args` | `_parse_args(argv: Sequence[str] \| None) -> argparse.Namespace` | L294 | 1 |
| `main` | `main(argv: Sequence[str] \| None) -> int` | L308 | 1 |

### Types & Interfaces
- `type_alias _DEFAULT_ARCHIVE_PATH` (L51)

## [`backend/tests/test_cemetery.py`](../backend/tests/test_cemetery.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_fresh_grid_is_created_once_and_survives_restart` | `test_fresh_grid_is_created_once_and_survives_restart(tmp_path: Path) -> None` | L15 | 0 |
| `test_existing_larger_grid_preserves_hidden_plots_without_their_influence` | `test_existing_larger_grid_preserves_hidden_plots_without_their_influence(tmp_path: Path) -> None` | L31 | 0 |
| `test_storage_failure_returns_service_unavailable` | `test_storage_failure_returns_service_unavailable(tmp_path: Path) -> None` | L57 | 0 |
| `test_concurrent_first_requests_initialize_postgres_once` | `test_concurrent_first_requests_initialize_postgres_once() -> None` | L69 | 0 |
| `test_edit_recalculates_grid_and_survives_restart` | `test_edit_recalculates_grid_and_survives_restart(tmp_path: Path) -> None` | L85 | 0 |
| `test_edit_adds_and_replaces_contributions` | `test_edit_adds_and_replaces_contributions(tmp_path: Path) -> None` | L99 | 0 |
| `test_invalid_edit_preserves_grid` | `test_invalid_edit_preserves_grid(tmp_path: Path, payload: dict[str, object]) -> None` | L120 | 0 |
| `test_failed_calculation_rolls_back_all_changes` | `test_failed_calculation_rolls_back_all_changes(tmp_path: Path) -> None` | L127 | 0 |
| `test_update_storage_failure_returns_service_unavailable` | `test_update_storage_failure_returns_service_unavailable(tmp_path: Path) -> None` | L138 | 0 |
| `test_postgres_concurrent_edits_preserve_both_anchors` | `test_postgres_concurrent_edits_preserve_both_anchors() -> None` | L147 | 0 |
| `test_nonfinite_price_is_rejected` | `test_nonfinite_price_is_rejected(tmp_path: Path) -> None` | L168 | 0 |
| `dirty_client` | `dirty_client(tmp_path_factory: pytest.TempPathFactory) -> TestClient` | L187 | 0 |
| `test_property_dirty_field_values_are_rejected` | `test_property_dirty_field_values_are_rejected(dirty_client: TestClient, payload: dict[str, object]) -> None` | L200 | 0 |
| `test_property_dirty_raw_bodies_are_rejected` | `test_property_dirty_raw_bodies_are_rejected(dirty_client: TestClient, raw_body: str \| bytes) -> None` | L219 | 0 |

## [`backend/tests/test_config.py`](../backend/tests/test_config.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_secret_str_masks_repr_and_str` | `test_secret_str_masks_repr_and_str() -> None` | L7 | 0 |
| `test_validation_error_hides_secret_input` | `test_validation_error_hides_secret_input() -> None` | L20 | 0 |
| `test_redact_secrets_replaces_raw_and_secret_str` | `test_redact_secrets_replaces_raw_and_secret_str() -> None` | L30 | 0 |
| `test_load_settings_reads_env` | `test_load_settings_reads_env(monkeypatch: pytest.MonkeyPatch) -> None` | L42 | 0 |

## [`backend/tests/test_demo_hybrid_rag_live.py`](../backend/tests/test_demo_hybrid_rag_live.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_telegram_fixture_parses_cleanly_with_zero_pii` | `test_telegram_fixture_parses_cleanly_with_zero_pii() -> None` | L14 | 0 |
| `test_demo_hybrid_rag_live_runs_end_to_end_offline` | `test_demo_hybrid_rag_live_runs_end_to_end_offline() -> None` | L59 | 0 |

## [`backend/tests/test_fake_retriever.py`](../backend/tests/test_fake_retriever.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_fake_retriever_adapter_satisfies_port_and_isolates_personas` | `test_fake_retriever_adapter_satisfies_port_and_isolates_personas() -> None` | L18 | 0 |
| `test_fake_retriever_multi_circle_idempotency_updates_and_stale_pruning` | `test_fake_retriever_multi_circle_idempotency_updates_and_stale_pruning() -> None` | L51 | 0 |
| `test_fake_retriever_enforces_persona_and_visibility_prefilters_before_limit` | `test_fake_retriever_enforces_persona_and_visibility_prefilters_before_limit() -> None` | L145 | 0 |
| `test_rrf_formula_and_dual_channel_boost_over_single_channel_hits` | `test_rrf_formula_and_dual_channel_boost_over_single_channel_hits() -> None` | L208 | 0 |

## [`backend/tests/test_health.py`](../backend/tests/test_health.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_health_returns_ok` | `test_health_returns_ok() -> None` | L6 | 0 |

## [`backend/tests/test_hybrid_rag.py`](../backend/tests/test_hybrid_rag.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_hybrid_search_query_rejects_invalid_persona_and_blank_query` | `test_hybrid_search_query_rejects_invalid_persona_and_blank_query() -> None` | L38 | 0 |
| `test_persona_id_and_fact_id_validated_at_ingest_and_candidate_boundaries` | `test_persona_id_and_fact_id_validated_at_ingest_and_candidate_boundaries() -> None` | L45 | 0 |
| `test_visibility_circle_defaults_and_isolation_across_domain_models` | `test_visibility_circle_defaults_and_isolation_across_domain_models() -> None` | L64 | 0 |
| `test_hybrid_search_query_normalizes_and_validates_allowed_visibilities` | `test_hybrid_search_query_normalizes_and_validates_allowed_visibilities() -> None` | L179 | 0 |
| `test_parse_telegram_export_converts_messages_entities_and_skips_service_entries` | `test_parse_telegram_export_converts_messages_entities_and_skips_service_entries() -> None` | L206 | 0 |
| `test_parse_telegram_export_rejects_unknown_visibility_and_malformed_payloads` | `test_parse_telegram_export_rejects_unknown_visibility_and_malformed_payloads() -> None` | L314 | 0 |
| `test_indexed_fact_document_rejects_non_finite_embedding` | `test_indexed_fact_document_rejects_non_finite_embedding() -> None` | L362 | 0 |
| `test_fuse_hybrid_rankings_combines_channels_and_enforces_tenant_scope` | `test_fuse_hybrid_rankings_combines_channels_and_enforces_tenant_scope() -> None` | L372 | 0 |
| `test_format_vector_literal_validates_dimension_and_finiteness` | `test_format_vector_literal_validates_dimension_and_finiteness() -> None` | L423 | 0 |
| `test_build_fts_or_query_escapes_tsquery_operators_and_deduplicates` | `test_build_fts_or_query_escapes_tsquery_operators_and_deduplicates() -> None` | L431 | 0 |
| `test_postgres_retriever_rejects_non_postgres_engine` | `test_postgres_retriever_rejects_non_postgres_engine() -> None` | L444 | 0 |
| `test_postgres_retriever_executes_parameterized_hybrid_rrf_query` | `test_postgres_retriever_executes_parameterized_hybrid_rrf_query() -> None` | L464 | 0 |
| `test_postgres_retriever_persists_and_scopes_visibility_in_crud_queries` | `test_postgres_retriever_persists_and_scopes_visibility_in_crud_queries() -> None` | L546 | 0 |
| `test_postgres_retriever_roundtrip_live_pgvector` | `test_postgres_retriever_roundtrip_live_pgvector() -> None` | L642 | 0 |
| `test_chunk_redacted_messages_splits_on_qa_turns_and_time_gaps` | `test_chunk_redacted_messages_splits_on_qa_turns_and_time_gaps() -> None` | L697 | 0 |
| `test_persona_archive_indexer_is_idempotent_and_prunes_stale_chunks` | `test_persona_archive_indexer_is_idempotent_and_prunes_stale_chunks() -> None` | L773 | 0 |
| `test_persona_archive_indexer_scopes_hashes_documents_and_pruning_by_visibility` | `test_persona_archive_indexer_scopes_hashes_documents_and_pruning_by_visibility() -> None` | L845 | 0 |

## [`backend/tests/test_llm_adapter.py`](../backend/tests/test_llm_adapter.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_ok_response` | `_ok_response(content: str, model: str) -> httpx2.Response` | L34 | 12 |
| `test_llm_client_sends_max_tokens_timeout_and_logs_safe_metrics` | `test_llm_client_sends_max_tokens_timeout_and_logs_safe_metrics(caplog: pytest.LogCaptureFixture) -> None` | L45 | 0 |
| `test_llm_client_omits_auth_header_for_local_ollama` | `test_llm_client_omits_auth_header_for_local_ollama() -> None` | L98 | 0 |
| `test_llm_client_retries_transient_http_errors_with_backoff` | `test_llm_client_retries_transient_http_errors_with_backoff(status_code: int) -> None` | L118 | 0 |
| `test_llm_client_retries_network_timeout_and_raises_after_exhaustion` | `test_llm_client_retries_network_timeout_and_raises_after_exhaustion() -> None` | L148 | 0 |
| `test_llm_client_fails_immediately_on_non_retryable_errors` | `test_llm_client_fails_immediately_on_non_retryable_errors(status_code: int) -> None` | L178 | 0 |
| `test_openai_compatible_persona_adapters_satisfy_ports` | `test_openai_compatible_persona_adapters_satisfy_ports() -> None` | L207 | 0 |
| `test_structured_output_self_correction_on_invalid_json_and_grounding` | `test_structured_output_self_correction_on_invalid_json_and_grounding() -> None` | L265 | 0 |
| `test_structured_output_raises_domain_error_on_none_content_after_retries` | `test_structured_output_raises_domain_error_on_none_content_after_retries() -> None` | L317 | 0 |
| `test_structured_output_raises_domain_error_on_length_overflow` | `test_structured_output_raises_domain_error_on_length_overflow() -> None` | L352 | 0 |
| `test_llm_client_sends_tools_and_parses_tool_calls` | `test_llm_client_sends_tools_and_parses_tool_calls() -> None` | L382 | 0 |
| `test_llm_client_preserves_content_with_tool_calls_and_dict_tool_choice` | `test_llm_client_preserves_content_with_tool_calls_and_dict_tool_choice() -> None` | L472 | 0 |
| `test_llm_client_rejects_malformed_tool_calls` | `test_llm_client_rejects_malformed_tool_calls(bad_tool_calls: list[object]) -> None` | L534 | 0 |
| `test_persona_chat_adapter_executes_tool_call_and_records_tool_calls_made` | `test_persona_chat_adapter_executes_tool_call_and_records_tool_calls_made() -> None` | L564 | 0 |
| `test_persona_chat_adapter_allows_up_to_three_tool_rounds_then_final_answer` | `test_persona_chat_adapter_allows_up_to_three_tool_rounds_then_final_answer() -> None` | L654 | 0 |
| `test_persona_chat_adapter_stops_after_max_tool_rounds_and_raises_on_persistent_tools` | `test_persona_chat_adapter_stops_after_max_tool_rounds_and_raises_on_persistent_tools() -> None` | L746 | 0 |
| `test_persona_chat_adapter_rejects_invalid_tool_calls_without_crashing` | `test_persona_chat_adapter_rejects_invalid_tool_calls_without_crashing(tool_name: str, raw_args: str) -> None` | L809 | 0 |
| `test_persona_chat_adapter_combines_tool_calling_with_structured_self_correction` | `test_persona_chat_adapter_combines_tool_calling_with_structured_self_correction() -> None` | L881 | 0 |
| `test_persona_chat_adapter_rejects_negative_max_tool_rounds` | `test_persona_chat_adapter_rejects_negative_max_tool_rounds() -> None` | L960 | 0 |
| `test_build_json_schema_response_format_normalizes_root_and_defs_strictly` | `test_build_json_schema_response_format_normalizes_root_and_defs_strictly() -> None` | L970 | 0 |

## [`backend/tests/test_llm_citations.py`](../backend/tests/test_llm_citations.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_ok_response` | `_ok_response(content: str) -> httpx2.Response` | L19 | 12 |
| `test_persona_chat_adapter_allows_citations_from_tool_fetched_facts` | `test_persona_chat_adapter_allows_citations_from_tool_fetched_facts() -> None` | L30 | 0 |
| `test_persona_chat_adapter_enforces_abstention_when_no_facts_provided` | `test_persona_chat_adapter_enforces_abstention_when_no_facts_provided() -> None` | L108 | 0 |

## [`backend/tests/test_llm_embeddings.py`](../backend/tests/test_llm_embeddings.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_openai_compatible_embedding_adapter_satisfies_port_and_preserves_order` | `test_openai_compatible_embedding_adapter_satisfies_port_and_preserves_order() -> None` | L16 | 0 |
| `test_embedding_adapter_retries_transient_errors_and_fails_on_401` | `test_embedding_adapter_retries_transient_errors_and_fails_on_401() -> None` | L57 | 0 |
| `test_embedding_adapter_rejects_count_or_dimension_mismatch` | `test_embedding_adapter_rejects_count_or_dimension_mismatch(payload: dict[str, object], texts: list[str], expected_dim: int \| None) -> None` | L110 | 0 |

## [`backend/tests/test_llm_streaming.py`](../backend/tests/test_llm_streaming.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_sse_response` | `_sse_response() -> httpx2.Response` | L22 | 3 |
| `test_stream_chat_completion_yields_deltas_and_retries_transient_error` | `test_stream_chat_completion_yields_deltas_and_retries_transient_error() -> None` | L35 | 0 |
| `test_stream_chat_completion_fails_immediately_on_401_and_rejects_empty` | `test_stream_chat_completion_fails_immediately_on_401_and_rejects_empty() -> None` | L69 | 0 |
| `test_persona_chat_adapter_stream_reply_runs_tools_then_streams_plain_text` | `test_persona_chat_adapter_stream_reply_runs_tools_then_streams_plain_text() -> None` | L102 | 0 |

## [`backend/tests/test_main.py`](../backend/tests/test_main.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_root_returns_hello_world` | `test_root_returns_hello_world() -> None` | L6 | 0 |

## [`backend/tests/test_persona_chat_sse.py`](../backend/tests/test_persona_chat_sse.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_parse_sse_events` | `_parse_sse_events(raw_body: str) -> list[dict[str, Any]]` | L15 | 4 |
| `test_chat_stream_returns_sse_events_with_offline_fake_default` | `test_chat_stream_returns_sse_events_with_offline_fake_default(monkeypatch: Any) -> None` | L27 | 0 |
| `test_chat_stream_rejects_invalid_input_with_422` | `test_chat_stream_rejects_invalid_input_with_422(monkeypatch: Any, persona_id: str, payload: dict[str, Any]) -> None` | L70 | 0 |
| `test_chat_stream_uses_injected_persona_chat_port` | `test_chat_stream_uses_injected_persona_chat_port() -> None` | L84 | 0 |
| `test_get_persona_chat_port_switches_by_llm_api_key` | `test_get_persona_chat_port_switches_by_llm_api_key(monkeypatch: Any) -> None` | L121 | 0 |
| `test_chat_stream_emits_redacted_error_event_on_failure` | `test_chat_stream_emits_redacted_error_event_on_failure(monkeypatch: Any) -> None` | L130 | 0 |
| `test_chat_stream_uses_live_stream_reply_for_openai_compatible_adapter` | `test_chat_stream_uses_live_stream_reply_for_openai_compatible_adapter() -> None` | L166 | 0 |

## [`backend/tests/test_persona_tools.py`](../backend/tests/test_persona_tools.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_allowlist_accepts_known_tools_and_rejects_unknown_tools` | `test_allowlist_accepts_known_tools_and_rejects_unknown_tools() -> None` | L27 | 0 |
| `test_search_persona_memory_args_validates_strict_types_and_bounds` | `test_search_persona_memory_args_validates_strict_types_and_bounds() -> None` | L40 | 0 |
| `test_search_persona_reactions_args_validates_strict_types_and_bounds` | `test_search_persona_reactions_args_validates_strict_types_and_bounds() -> None` | L71 | 0 |
| `test_tool_args_reject_path_traversal_null_bytes_and_control_tags` | `test_tool_args_reject_path_traversal_null_bytes_and_control_tags(malicious_payload: str) -> None` | L100 | 0 |
| `test_validate_tool_arguments_enforces_allowlist_and_dispatches_schema` | `test_validate_tool_arguments_enforces_allowlist_and_dispatches_schema() -> None` | L111 | 0 |
| `test_truncate_tool_output_caps_length_deterministically` | `test_truncate_tool_output_caps_length_deterministically() -> None` | L131 | 0 |
| `test_dispatcher_search_persona_memory_scopes_to_active_persona` | `test_dispatcher_search_persona_memory_scopes_to_active_persona() -> None` | L157 | 0 |
| `test_dispatcher_search_persona_reactions_scopes_to_active_persona` | `test_dispatcher_search_persona_reactions_scopes_to_active_persona() -> None` | L199 | 0 |
| `test_dispatcher_blocks_non_allowlisted_tools_and_invalid_inputs` | `test_dispatcher_blocks_non_allowlisted_tools_and_invalid_inputs() -> None` | L241 | 0 |
| `test_dispatcher_enforces_cross_tenant_isolation_and_truncation` | `test_dispatcher_enforces_cross_tenant_isolation_and_truncation() -> None` | L276 | 0 |

## [`backend/tests/test_personas_guardrails.py`](../backend/tests/test_personas_guardrails.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_attack_oversized_archive_message_rejected` | `test_attack_oversized_archive_message_rejected() -> None` | L23 | 0 |
| `test_attack_too_many_archive_messages_rejected` | `test_attack_too_many_archive_messages_rejected() -> None` | L33 | 0 |
| `test_attack_oversized_chat_query_rejected` | `test_attack_oversized_chat_query_rejected() -> None` | L43 | 0 |
| `test_attack_pii_and_secrets_in_archive_are_scrubbed` | `test_attack_pii_and_secrets_in_archive_are_scrubbed() -> None` | L49 | 0 |
| `test_attack_indirect_injection_in_archive_is_neutralized_on_ingest` | `test_attack_indirect_injection_in_archive_is_neutralized_on_ingest() -> None` | L81 | 0 |
| `test_attack_prompt_injection_delimiter_breakout_is_neutralized` | `test_attack_prompt_injection_delimiter_breakout_is_neutralized() -> None` | L103 | 0 |
| `test_build_isolated_prompt_context_tags_source_and_visibility_and_escapes_retrieved_chunk` | `test_build_isolated_prompt_context_tags_source_and_visibility_and_escapes_retrieved_chunk() -> None` | L129 | 0 |
| `test_attack_cross_tenant_rag_fact_is_blocked` | `test_attack_cross_tenant_rag_fact_is_blocked() -> None` | L151 | 0 |
| `test_attack_excessive_rag_facts_rejected` | `test_attack_excessive_rag_facts_rejected() -> None` | L165 | 0 |
| `test_attack_fact_id_attribute_breakout_rejected` | `test_attack_fact_id_attribute_breakout_rejected(bad_fact_id: str) -> None` | L186 | 0 |
| `test_persona_reply_citations_and_answer_compatibility` | `test_persona_reply_citations_and_answer_compatibility() -> None` | L200 | 0 |
| `test_validate_persona_reply_grounding_enforces_citations_and_abstention` | `test_validate_persona_reply_grounding_enforces_citations_and_abstention() -> None` | L221 | 0 |

## [`backend/tests/test_personas_ports.py`](../backend/tests/test_personas_ports.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_fake_adapters_satisfy_persona_ports` | `test_fake_adapters_satisfy_persona_ports() -> None` | L22 | 0 |
| `test_fake_chat_adapter_abstains_on_empty_facts_and_catches_hallucinated_chunk_id` | `test_fake_chat_adapter_abstains_on_empty_facts_and_catches_hallucinated_chunk_id() -> None` | L50 | 0 |

## [`backend/tests/test_valuation.py`](../backend/tests/test_valuation.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_values_plot_with_ordered_anchor_breakdown` | `test_values_plot_with_ordered_anchor_breakdown() -> None` | L10 | 0 |
| `test_empty_and_zero_weight_anchors` | `test_empty_and_zero_weight_anchors() -> None` | L23 | 0 |
| `test_rejects_invalid_inputs_and_nonfinite_results` | `test_rejects_invalid_inputs_and_nonfinite_results(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> None` | L49 | 0 |
| `test_property_bounds_and_structure` | `test_property_bounds_and_structure(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> None` | L70 | 0 |
| `test_property_translation_invariance` | `test_property_translation_invariance(plot: tuple[float, float], shift: tuple[float, float], base_price: float, anchors: list[Anchor]) -> None` | L96 | 0 |
| `test_property_rotation_and_reflection_invariance` | `test_property_rotation_and_reflection_invariance(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> None` | L120 | 0 |
| `test_property_monotonic_in_weight` | `test_property_monotonic_in_weight(plot: tuple[float, float], base_price: float, pos: tuple[float, float], w1: float, w2: float, decay: float, rest: list[Anchor]) -> None` | L150 | 0 |
| `test_property_monotonic_in_decay` | `test_property_monotonic_in_decay(plot: tuple[float, float], base_price: float, pos: tuple[float, float], weight: float, d1: float, d2: float, rest: list[Anchor]) -> None` | L177 | 0 |
| `test_property_monotonic_in_distance` | `test_property_monotonic_in_distance(p1: tuple[float, float], p2: tuple[float, float], base_price: float, anchor: Anchor) -> None` | L196 | 0 |
| `test_property_rejects_nonfinite_plot` | `test_property_rejects_nonfinite_plot(bad_plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> None` | L221 | 0 |
| `test_property_rejects_invalid_base_price` | `test_property_rejects_invalid_base_price(plot: tuple[float, float], bad_base_price: float, anchors: list[Anchor]) -> None` | L237 | 0 |
| `test_property_rejects_invalid_anchor` | `test_property_rejects_invalid_anchor(plot: tuple[float, float], base_price: float, bad_anchor: Anchor) -> None` | L281 | 0 |
| `test_property_subnormal_and_tiny_decay_underflows_safely` | `test_property_subnormal_and_tiny_decay_underflows_safely(plot: tuple[float, float], base_price: float, pos: tuple[float, float], weight: float, decay: float) -> None` | L294 | 0 |
| `test_normalizes_negative_zero_to_positive_zero` | `test_normalizes_negative_zero_to_positive_zero() -> None` | L308 | 0 |

## [`frontend/src/components/PersonaChatDrawer.test.ts`](../frontend/src/components/PersonaChatDrawer.test.ts)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `makeSseResponse` | `makeSseResponse(frames: string[]) -> Response` | L6 | 1 |
| `mountDrawer` | `mountDrawer(personaId = 'plot-0-0', plotLabel = '1 / 1')` | L30 | 0 |

## [`frontend/src/core/config.ts`](../frontend/src/core/config.ts)

### Classes
- **`class SecretValue`** (L3)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `createSafeConfig` | `createSafeConfig()` | L29 | 1 |
| `redactSecrets` | `redactSecrets()` | L48 | 1 |
| `SecretValue.reveal` | `reveal() -> string` | L10 | 2 |
| `SecretValue.toString` | `toString() -> string` | L14 | 0 |
| `SecretValue.toJSON` | `toJSON() -> string` | L18 | 1 |

### Types & Interfaces
- `interface SafeClientConfig` (L23)

## [`frontend/src/personas/chatStream.test.ts`](../frontend/src/personas/chatStream.test.ts)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `makeSseStream` | `makeSseStream(chunks: string[]) -> ReadableStream<Uint8Array>` | L4 | 0 |

## [`frontend/src/personas/chatStream.ts`](../frontend/src/personas/chatStream.ts)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `parseSseBlock` | `parseSseBlock(block: string) -> PersonaChatStreamEvent \| null` | L29 | 1 |
| `consumeSseBody` | `consumeSseBody()` | L46 | 1 |
| `streamPersonaChat` | `streamPersonaChat(options: StreamPersonaChatOptions) -> Promise<void>` | L73 | 1 |

### Types & Interfaces
- `interface Citation` (L1)
- `interface PersonaReply` (L6)
- `type PersonaChatStreamEvent` (L14)
- `interface StreamPersonaChatOptions` (L21)

## [`frontend/tests/App.test.ts`](../frontend/tests/App.test.ts)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `mount` | `mount()` | L15 | 2 |
