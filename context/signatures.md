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
- **`class OpenAICompatibleLLMClient`** (L62)
  *Async OpenAI-compatible HTTP client with timeouts, bounded retries, and safe telemetry.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_parse_stream_line` | `_parse_stream_line(line: str) -> dict[str, Any] \| None` | L306 | 1 |
| `_extract_stream_delta` | `_extract_stream_delta(chunk: dict[str, Any]) -> str` | L322 | 1 |
| `_parse_tool_calls` | `_parse_tool_calls(raw_tool_calls: Any) -> list[LLMToolCall]` | L333 | 1 |
| `_extract_message` | `_extract_message(data: dict[str, Any]) -> tuple[str, list[LLMToolCall]]` | L352 | 1 |
| `LLMClientError.__init__` | `__init__(self, message: str) -> None` | L22 | 0 |
| `OpenAICompatibleLLMClient.__init__` | `__init__(self) -> None` | L65 | 1 |
| `OpenAICompatibleLLMClient._build_headers` | `_build_headers(self) -> dict[str, str]` | L102 | 2 |
| `OpenAICompatibleLLMClient._safe_error_message` | `_safe_error_message(self, text: str) -> str` | L110 | 2 |
| `OpenAICompatibleLLMClient._build_payload` | `_build_payload(self, messages: Sequence[Mapping[str, Any]]) -> dict[str, Any]` | L113 | 2 |
| `OpenAICompatibleLLMClient._build_result` | `_build_result(self, data: dict[str, Any], started_at: float) -> LLMCompletionResult` | L139 | 1 |
| `OpenAICompatibleLLMClient.chat_completion` | `chat_completion(self, messages: Sequence[Mapping[str, Any]]) -> LLMCompletionResult` | L163 | 10 |
| `OpenAICompatibleLLMClient._consume_stream` | `_consume_stream(self, response: httpx2.Response, started_at: float) -> AsyncIterator[str]` | L218 | 1 |
| `OpenAICompatibleLLMClient.stream_chat_completion` | `stream_chat_completion(self, messages: Sequence[Mapping[str, Any]]) -> AsyncIterator[str]` | L254 | 3 |

### Types & Interfaces
- `type_alias _TRANSIENT_STATUS_CODES` (L15)
- `type_alias _NON_RETRYABLE_STATUS_CODES` (L16)

## [`backend/app/adapters/llm/personas.py`](../backend/app/adapters/llm/personas.py)

### Classes
- **`class OpenAICompatiblePersonaExtractorAdapter`** (L203)
  *Implements PersonaExtractorPort for Telegram chat exports with constrained decoding.*
- **`class OpenAICompatiblePersonaChatAdapter`** (L242)
  *Implements PersonaChatPort with bounded tool calling, constrained decoding, and grounding.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_build_json_schema_response_format` | `_build_json_schema_response_format(schema_name: str, model_cls: type[BaseModel]) -> dict[str, Any]` | L35 | 2 |
| `_build_persona_tools` | `_build_persona_tools() -> list[dict[str, Any]]` | L52 | 1 |
| `_execute_tool_call` | `_execute_tool_call(dispatcher: PersonaToolDispatcher, persona_id: str, tool_call: LLMToolCall) -> tuple[str, bool]` | L74 | 1 |
| `_run_tool_loop` | `_run_tool_loop() -> tuple[list[str], LLMCompletionResult \| None]` | L91 | 2 |
| `_assistant_tool_call_message` | `_assistant_tool_call_message(result: LLMCompletionResult) -> dict[str, Any]` | L130 | 1 |
| `_complete_structured` | `_complete_structured() -> TModel` | L146 | 2 |
| `OpenAICompatiblePersonaExtractorAdapter.__init__` | `__init__(self, client: OpenAICompatibleLLMClient) -> None` | L206 | 1 |
| `OpenAICompatiblePersonaExtractorAdapter.extract_profile` | `extract_profile(self, chunks: list[RedactedChunk]) -> PersonaProfile` | L215 | 2 |
| `OpenAICompatiblePersonaChatAdapter.__init__` | `__init__(self, client: OpenAICompatibleLLMClient) -> None` | L245 | 1 |
| `OpenAICompatiblePersonaChatAdapter.generate_reply` | `generate_reply(self, profile: PersonaProfile, facts: list[RetrievedFact], user_message: str) -> PersonaReply` | L260 | 11 |
| `OpenAICompatiblePersonaChatAdapter.stream_reply` | `stream_reply(self, profile: PersonaProfile, facts: list[RetrievedFact], user_message: str) -> AsyncIterator[dict[str, Any]]` | L311 | 2 |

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
- **`class PersonaStructuredOutputError`** (L24)
  *Raised when LLM output fails structured schema or domain validation after retries.*
- **`class PersonaProfile`** (L28)
  *Strict structured persona style and boundaries extracted from Telegram chat archives.*
- **`class PersonaReply`** (L52)
  *Strict grounded persona reply returned by a chat adapter.*
- **`class PersonaExtractorPort`** (L83)
  *Extracts structured persona style and boundaries from PII-redacted chunks.*
- **`class EmbeddingPort`** (L89)
  *Generates vector embeddings for redacted text chunks and queries.*
- **`class PersonaChatPort`** (L95)
  *Generates a grounded persona reply given profile, retrieved facts, and query.*
- **`class JudgeEvaluatorPort`** (L106)
  *Evaluates persona grounding and boundary adherence for Week 4 evals.*
- **`class PersonaReaction`** (L118)
  *Emotional reaction or behavioral example scoped to a single persona.*
- **`class PersonaMemoryPort`** (L129)
  *Searches biographical facts strictly scoped to a single persona.*
- **`class PersonaReactionsPort`** (L140)
  *Searches emotional reactions and behavioral examples scoped to a single persona.*
- **`class PersonaToolDispatcher`** (L151)
  *Validates, dispatches, scopes, and truncates read-only persona tool calls.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `validate_persona_reply_grounding` | `validate_persona_reply_grounding(reply: PersonaReply, facts: list[RetrievedFact]) -> PersonaReply` | L69 | 1 |
| `PersonaProfile._tone_not_blank` | `_tone_not_blank(cls, value: str) -> str` | L39 | 0 |
| `PersonaProfile._items_not_blank` | `_items_not_blank(cls, values: list[str]) -> list[str]` | L46 | 0 |
| `PersonaReply._text_not_blank` | `_text_not_blank(cls, value: str) -> str` | L63 | 0 |
| `PersonaExtractorPort.extract_profile` | `extract_profile(self, chunks: list[RedactedChunk]) -> PersonaProfile` | L86 | 2 |
| `EmbeddingPort.embed_texts` | `embed_texts(self, texts: list[str]) -> list[list[float]]` | L92 | 1 |
| `PersonaChatPort.generate_reply` | `generate_reply(self, profile: PersonaProfile, facts: list[RetrievedFact], user_message: str) -> PersonaReply` | L98 | 11 |
| `JudgeEvaluatorPort.evaluate_reply` | `evaluate_reply(self, profile: PersonaProfile, facts: list[RetrievedFact], user_message: str, reply: PersonaReply) -> float` | L109 | 1 |
| `PersonaMemoryPort.search_persona_memory` | `search_persona_memory(self, persona_id: str, query: str, limit: int) -> list[RetrievedFact]` | L132 | 1 |
| `PersonaReactionsPort.search_persona_reactions` | `search_persona_reactions(self, persona_id: str, situation: str, limit: int) -> list[PersonaReaction]` | L143 | 1 |
| `PersonaToolDispatcher.__init__` | `__init__(self, memory_port: PersonaMemoryPort, reactions_port: PersonaReactionsPort, max_output_chars: int) -> None` | L154 | 1 |
| `PersonaToolDispatcher.dispatch` | `dispatch(self, persona_id: str, tool_name: str, raw_args: dict[str, Any]) -> str` | L164 | 5 |
| `PersonaToolDispatcher._serialize_facts` | `_serialize_facts(persona_id: str, facts: list[RetrievedFact]) -> str` | L193 | 1 |
| `PersonaToolDispatcher._serialize_reactions` | `_serialize_reactions(persona_id: str, reactions: list[PersonaReaction]) -> str` | L208 | 1 |

### Types & Interfaces
- `type_alias MAX_PROFILE_NOTES` (L17)
- `type_alias MAX_PROFILE_BOUNDARIES` (L18)
- `type_alias MAX_REPLY_CHARS` (L19)

## [`backend/app/personas/domain.py`](../backend/app/personas/domain.py)

### Classes
- **`class RawChatMessage`** (L36)
  *Single untrusted chat message from an exported Telegram/WhatsApp archive.*
- **`class ArchiveIngestInput`** (L46)
  *Bounded archive payload for the ingestion/parser pipeline (LLM10).*
- **`class RedactedChunk`** (L55)
  *PII-scrubbed chunk safe for embedding and LLM extraction (LLM02).*
- **`class PersonaChatQuery`** (L66)
  *Bounded user query for the Persona Clone Agent (LLM10).*
- **`class RetrievedFact`** (L89)
  *Biographical fact retrieved from Hybrid RAG, scoped to a single persona.*
- **`class IsolatedPromptContext`** (L100)
  *Prompt payload with system instructions separated from neutralized untrusted data (LLM01).*
- **`class SearchPersonaMemoryArgs`** (L181)
  *Strict validated arguments for the read-only search_persona_memory tool.*
- **`class SearchPersonaReactionsArgs`** (L190)
  *Strict validated arguments for the read-only search_persona_reactions tool.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `scrub_pii` | `scrub_pii(text: str) -> str` | L110 | 5 |
| `neutralize_untrusted_text` | `neutralize_untrusted_text(text: str) -> str` | L118 | 4 |
| `redact_archive_messages` | `redact_archive_messages(archive: ArchiveIngestInput) -> list[RedactedChunk]` | L123 | 2 |
| `build_isolated_prompt_context` | `build_isolated_prompt_context(query: PersonaChatQuery, facts: list[RetrievedFact]) -> IsolatedPromptContext` | L136 | 6 |
| `_validate_safe_tool_text` | `_validate_safe_tool_text(value: str) -> str` | L161 | 0 |
| `validate_allowed_tool_name` | `validate_allowed_tool_name(tool_name: str) -> str` | L207 | 2 |
| `validate_tool_arguments` | `validate_tool_arguments(tool_name: str, raw_args: dict[str, Any]) -> PersonaToolArgs` | L214 | 2 |
| `truncate_tool_output` | `truncate_tool_output(output: str, max_chars: int) -> str` | L221 | 2 |
| `PersonaChatQuery._valid_persona_id` | `_valid_persona_id(cls, value: str) -> str` | L76 | 0 |
| `PersonaChatQuery._non_blank_user_message` | `_non_blank_user_message(cls, value: str) -> str` | L83 | 0 |

### Types & Interfaces
- `type_alias MAX_ARCHIVE_MESSAGES` (L6)
- `type_alias MAX_MESSAGE_CHARS` (L7)
- `type_alias MAX_CHAT_QUERY_CHARS` (L8)
- `type_alias MAX_RETRIEVED_FACTS` (L9)
- `type_alias MAX_TOOL_QUERY_CHARS` (L10)
- `type_alias MAX_TOOL_LIMIT` (L11)
- `type_alias DEFAULT_TOOL_LIMIT` (L12)
- `type_alias MAX_TOOL_OUTPUT_CHARS` (L13)
- `type_alias TOOL_OUTPUT_TRUNCATION_MARKER` (L14)
- `type_alias _DELIMITER_TAG_RE` (L31)
- `type_alias _SAFE_FACT_ID_RE` (L32)
- `type_alias _SAFE_PERSONA_ID_RE` (L33)

## [`backend/app/personas/infrastructure.py`](../backend/app/personas/infrastructure.py)

### Classes
- **`class FakePersonaExtractorAdapter`** (L5)
  *Deterministic in-memory extractor adapter for offline tests.*
- **`class FakeEmbeddingAdapter`** (L21)
  *Deterministic in-memory embedding adapter for offline tests.*
- **`class FakePersonaChatAdapter`** (L28)
  *Deterministic in-memory chat adapter for offline tests.*
- **`class FakeJudgeEvaluatorAdapter`** (L46)
  *Deterministic in-memory judge evaluator for offline tests.*
- **`class FakePersonaMemoryAdapter`** (L70)
  *Deterministic in-memory biographical memory adapter for offline tests.*
- **`class FakePersonaReactionsAdapter`** (L92)
  *Deterministic in-memory behavioral reaction adapter for offline tests.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_token_overlap_score` | `_token_overlap_score(query: str, text: str) -> int` | L63 | 2 |
| `FakePersonaExtractorAdapter.__init__` | `__init__(self, tone: str) -> None` | L8 | 1 |
| `FakePersonaExtractorAdapter.extract_profile` | `extract_profile(self, chunks: list[RedactedChunk]) -> PersonaProfile` | L11 | 2 |
| `FakeEmbeddingAdapter.embed_texts` | `embed_texts(self, texts: list[str]) -> list[list[float]]` | L24 | 1 |
| `FakePersonaChatAdapter.generate_reply` | `generate_reply(self, profile: PersonaProfile, facts: list[RetrievedFact], user_message: str) -> PersonaReply` | L31 | 11 |
| `FakeJudgeEvaluatorAdapter.evaluate_reply` | `evaluate_reply(self, profile: PersonaProfile, facts: list[RetrievedFact], user_message: str, reply: PersonaReply) -> float` | L49 | 1 |
| `FakePersonaMemoryAdapter.__init__` | `__init__(self, facts: list[RetrievedFact] \| None) -> None` | L73 | 1 |
| `FakePersonaMemoryAdapter.search_persona_memory` | `search_persona_memory(self, persona_id: str, query: str, limit: int) -> list[RetrievedFact]` | L76 | 1 |
| `FakePersonaReactionsAdapter.__init__` | `__init__(self, reactions: list[PersonaReaction] \| None) -> None` | L95 | 1 |
| `FakePersonaReactionsAdapter.search_persona_reactions` | `search_persona_reactions(self, persona_id: str, situation: str, limit: int) -> list[PersonaReaction]` | L98 | 1 |

## [`backend/app/personas/router.py`](../backend/app/personas/router.py)

### Classes
- **`class PersonaChatStreamRequest`** (L39)
  *Request body for streaming persona chat.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `get_persona_chat_port` | `get_persona_chat_port() -> PersonaChatPort` | L47 | 1 |
| `_format_sse` | `_format_sse(payload: dict[str, Any]) -> str` | L65 | 1 |
| `_chunk_text` | `_chunk_text(text: str, chunk_size: int) -> list[str]` | L70 | 1 |
| `_sanitize_error_detail` | `_sanitize_error_detail(exc: Exception) -> str` | L75 | 1 |
| `stream_persona_chat` | `stream_persona_chat(persona_id: str, body: PersonaChatStreamRequest, chat_port: Annotated[PersonaChatPort, Depends(get_persona_chat_port)]) -> StreamingResponse` | L83 | 0 |

### Types & Interfaces
- `type_alias _DEFAULT_PROFILE` (L32)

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

## [`backend/tests/test_health.py`](../backend/tests/test_health.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_health_returns_ok` | `test_health_returns_ok() -> None` | L6 | 0 |

## [`backend/tests/test_llm_adapter.py`](../backend/tests/test_llm_adapter.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_ok_response` | `_ok_response(content: str, model: str) -> httpx2.Response` | L34 | 10 |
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
| `test_chat_stream_rejects_invalid_input_with_422` | `test_chat_stream_rejects_invalid_input_with_422(monkeypatch: Any, persona_id: str, payload: dict[str, Any]) -> None` | L68 | 0 |
| `test_chat_stream_uses_injected_persona_chat_port` | `test_chat_stream_uses_injected_persona_chat_port() -> None` | L82 | 0 |
| `test_get_persona_chat_port_switches_by_llm_api_key` | `test_get_persona_chat_port_switches_by_llm_api_key(monkeypatch: Any) -> None` | L114 | 0 |
| `test_chat_stream_emits_redacted_error_event_on_failure` | `test_chat_stream_emits_redacted_error_event_on_failure(monkeypatch: Any) -> None` | L123 | 0 |
| `test_chat_stream_uses_live_stream_reply_for_openai_compatible_adapter` | `test_chat_stream_uses_live_stream_reply_for_openai_compatible_adapter() -> None` | L159 | 0 |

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
| `test_attack_oversized_archive_message_rejected` | `test_attack_oversized_archive_message_rejected() -> None` | L18 | 0 |
| `test_attack_too_many_archive_messages_rejected` | `test_attack_too_many_archive_messages_rejected() -> None` | L28 | 0 |
| `test_attack_oversized_chat_query_rejected` | `test_attack_oversized_chat_query_rejected() -> None` | L38 | 0 |
| `test_attack_pii_and_secrets_in_archive_are_scrubbed` | `test_attack_pii_and_secrets_in_archive_are_scrubbed() -> None` | L44 | 0 |
| `test_attack_indirect_injection_in_archive_is_neutralized_on_ingest` | `test_attack_indirect_injection_in_archive_is_neutralized_on_ingest() -> None` | L76 | 0 |
| `test_attack_prompt_injection_delimiter_breakout_is_neutralized` | `test_attack_prompt_injection_delimiter_breakout_is_neutralized() -> None` | L98 | 0 |
| `test_attack_cross_tenant_rag_fact_is_blocked` | `test_attack_cross_tenant_rag_fact_is_blocked() -> None` | L124 | 0 |
| `test_attack_excessive_rag_facts_rejected` | `test_attack_excessive_rag_facts_rejected() -> None` | L138 | 0 |
| `test_attack_fact_id_attribute_breakout_rejected` | `test_attack_fact_id_attribute_breakout_rejected(bad_fact_id: str) -> None` | L159 | 0 |

## [`backend/tests/test_personas_ports.py`](../backend/tests/test_personas_ports.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_fake_adapters_satisfy_persona_ports` | `test_fake_adapters_satisfy_persona_ports() -> None` | L20 | 0 |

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
| `parseSseBlock` | `parseSseBlock(block: string) -> PersonaChatStreamEvent \| null` | L22 | 1 |
| `consumeSseBody` | `consumeSseBody()` | L39 | 1 |
| `streamPersonaChat` | `streamPersonaChat(options: StreamPersonaChatOptions) -> Promise<void>` | L66 | 1 |

### Types & Interfaces
- `interface PersonaReply` (L1)
- `type PersonaChatStreamEvent` (L7)
- `interface StreamPersonaChatOptions` (L14)

## [`frontend/tests/App.test.ts`](../frontend/tests/App.test.ts)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `mount` | `mount()` | L15 | 2 |
