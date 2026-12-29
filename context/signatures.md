# Codebase Signatures & Symbol Index

Quick-reference catalog of function and method signatures, arguments, and return types.

## [`backend/app/adapters/caching/budget.py`](../backend/app/adapters/caching/budget.py)

### Classes
- **`class BudgetExceededError`** (L14)
  *Raised before an LLM call when a per-request or sliding-window budget cap is exceeded.*
- **`class BudgetConfig`** (L24)
  *Hard caps for per-request tokens/cost and sliding-window session/tenant/CI spend.*
- **`class SlidingWindowBudgetTracker`** (L36)
  *Thread-safe sliding-window USD spend tracker keyed by user, session, or CI run.*
- **`class BudgetGuardLLMAdapter`** (L85)
  *LLMPort decorator enforcing hard token and USD cost caps before calling the LLM.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `estimate_input_tokens` | `estimate_input_tokens(messages: Sequence[AgentMessage], tools: Sequence[ToolSpec]) -> int` | L77 | 1 |
| `BudgetExceededError.__init__` | `__init__(self, message: str) -> None` | L17 | 5 |
| `SlidingWindowBudgetTracker.__init__` | `__init__(self) -> None` | L39 | 6 |
| `SlidingWindowBudgetTracker._prune_locked` | `_prune_locked(self, scope_key: str, now: float) -> deque[tuple[float, float]]` | L52 | 2 |
| `SlidingWindowBudgetTracker.current_spend` | `current_spend(self, scope_key: str) -> float` | L59 | 3 |
| `SlidingWindowBudgetTracker.record_spend` | `record_spend(self, scope_key: str, cost_usd: float) -> float` | L66 | 1 |
| `BudgetGuardLLMAdapter.__init__` | `__init__(self, inner: LLMPort) -> None` | L88 | 6 |
| `BudgetGuardLLMAdapter.complete` | `complete(self, messages: Sequence[AgentMessage], tools: Sequence[ToolSpec]) -> LLMResponse` | L110 | 17 |

## [`backend/app/adapters/caching/prompt_layout.py`](../backend/app/adapters/caching/prompt_layout.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `format_tool_descriptions_prefix` | `format_tool_descriptions_prefix(tools: Sequence[ToolSpec]) -> str` | L6 | 1 |
| `build_cache_friendly_messages` | `build_cache_friendly_messages() -> list[AgentMessage]` | L16 | 1 |

## [`backend/app/adapters/caching/response_cache.py`](../backend/app/adapters/caching/response_cache.py)

### Classes
- **`class CachedLLMEntry`** (L16)
  *Serialized LLMResponse cached with expiration timestamp.*
- **`class ResponseCacheBackend`** (L27)
  *Storage backend for Exact Response Cache with TTL.*
- **`class InMemoryTTLCache`** (L35)
  *Thread-safe in-memory TTL cache.*
- **`class SqlAlchemyTTLCache`** (L69)
  *SQLAlchemy-backed persistent TTL cache (PostgreSQL in prod, SQLite in tests).*
- **`class CachingLLMAdapter`** (L149)
  *LLMPort decorator providing Exact Response Cache with TTL for deterministic (temperature==0) calls.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_normalize_text` | `_normalize_text(text: str) -> str` | L115 | 1 |
| `build_exact_cache_key` | `build_exact_cache_key() -> str` | L119 | 1 |
| `ResponseCacheBackend.get` | `get(self, key: str) -> CachedLLMEntry \| None` | L30 | 70 |
| `ResponseCacheBackend.set` | `set(self, key: str, entry: CachedLLMEntry) -> None` | L32 | 17 |
| `InMemoryTTLCache.__init__` | `__init__(self) -> None` | L38 | 6 |
| `InMemoryTTLCache.get` | `get(self, key: str) -> CachedLLMEntry \| None` | L43 | 69 |
| `InMemoryTTLCache.set` | `set(self, key: str, entry: CachedLLMEntry) -> None` | L54 | 17 |
| `SqlAlchemyTTLCache.__init__` | `__init__(self, engine: Engine) -> None` | L72 | 6 |
| `SqlAlchemyTTLCache.get` | `get(self, key: str) -> CachedLLMEntry \| None` | L82 | 70 |
| `SqlAlchemyTTLCache.set` | `set(self, key: str, entry: CachedLLMEntry) -> None` | L100 | 17 |
| `CachingLLMAdapter.__init__` | `__init__(self, inner: LLMPort) -> None` | L152 | 6 |
| `CachingLLMAdapter.cache_hits` | `cache_hits(self) -> int` | L183 | 0 |
| `CachingLLMAdapter.complete` | `complete(self, messages: Sequence[AgentMessage], tools: Sequence[ToolSpec]) -> LLMResponse` | L187 | 17 |

### Types & Interfaces
- `type_alias _CACHE_METADATA` (L59)
- `type_alias _LLM_CACHE_TABLE` (L60)

## [`backend/app/adapters/guardrails/context_isolation.py`](../backend/app/adapters/guardrails/context_isolation.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `neutralize_context_delimiters` | `neutralize_context_delimiters(text: str) -> str` | L16 | 1 |
| `wrap_untrusted_context` | `wrap_untrusted_context(content: str) -> str` | L21 | 1 |

### Types & Interfaces
- `type_alias _TAG_ESCAPE_RE` (L5)
- `type_alias CONTEXT_ISOLATION_INSTRUCTION` (L10)

## [`backend/app/adapters/guardrails/execution_guard.py`](../backend/app/adapters/guardrails/execution_guard.py)

### Classes
- **`class ToolArgumentValidationError`** (L13)
  *Raised when tool arguments fail Execution Guard safety validation.*
- **`class GuardedToolExecutorAdapter`** (L49)
  *Execution Guard around ToolExecutorPort: validates arguments and enforces HITL on destructive tools.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `validate_tool_arguments` | `validate_tool_arguments(arguments: dict[str, Any]) -> None` | L17 | 3 |
| `_validate_value` | `_validate_value(key: str, value: Any) -> None` | L29 | 1 |
| `GuardedToolExecutorAdapter.__init__` | `__init__(self, inner: ToolExecutorPort) -> None` | L52 | 6 |
| `GuardedToolExecutorAdapter.list_tools` | `list_tools(self) -> list[ToolSpec]` | L64 | 9 |
| `GuardedToolExecutorAdapter.execute` | `execute(self, tool_name: str, arguments: dict[str, Any]) -> ToolResult` | L69 | 38 |

### Types & Interfaces
- `type_alias _DEFAULT_MAX_ARG_CHARS` (L8)
- `type_alias _PATH_TRAVERSAL_RE` (L9)
- `type_alias _SHELL_INJECTION_RE` (L10)

## [`backend/app/adapters/guardrails/input_guard.py`](../backend/app/adapters/guardrails/input_guard.py)

### Classes
- **`class PromptInjectionDetectedError`** (L46)
  *Raised when Input Guard detects a direct prompt injection or instruction override.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `normalize_user_input` | `normalize_user_input(text: str) -> str` | L54 | 1 |
| `validate_user_input` | `validate_user_input(text: str) -> str` | L60 | 4 |
| `PromptInjectionDetectedError.__init__` | `__init__(self, message: str) -> None` | L49 | 5 |

### Types & Interfaces
- `type_alias DEFAULT_MAX_INPUT_CHARS` (L4)
- `type_alias _CONTROL_CHARS_RE` (L6)

## [`backend/app/adapters/guardrails/llm_adapter.py`](../backend/app/adapters/guardrails/llm_adapter.py)

### Classes
- **`class GuardrailedLLMAdapter`** (L17)
  *LLMPort decorator combining Input Guard, before_llm PII/Secret redaction, and Output Guard.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `GuardrailedLLMAdapter.__init__` | `__init__(self, inner: LLMPort) -> None` | L20 | 6 |
| `GuardrailedLLMAdapter.complete` | `complete(self, messages: Sequence[AgentMessage], tools: Sequence[ToolSpec]) -> LLMResponse` | L36 | 17 |

## [`backend/app/adapters/guardrails/output_guard.py`](../backend/app/adapters/guardrails/output_guard.py)

### Classes
- **`class OutputLeakageError`** (L14)
  *Raised when Output Guard detects system prompt or secret leakage in model output.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `guard_output_text` | `guard_output_text(text: str) -> str` | L22 | 3 |
| `validate_output_reply` | `validate_output_reply(reply: PersonaReply) -> PersonaReply` | L52 | 1 |
| `OutputLeakageError.__init__` | `__init__(self, message: str) -> None` | L17 | 5 |

## [`backend/app/adapters/guardrails/redactor.py`](../backend/app/adapters/guardrails/redactor.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `redact_pii_and_secrets` | `redact_pii_and_secrets(text: str) -> str` | L20 | 4 |
| `before_llm` | `before_llm(text: str) -> str` | L34 | 3 |
| `before_log` | `before_log(text: str) -> str` | L39 | 1 |

### Types & Interfaces
- `type_alias _PRIVATE_KEY_RE` (L3)
- `type_alias _BEARER_TOKEN_RE` (L7)
- `type_alias _API_KEY_PREFIX_RE` (L8)
- `type_alias _KV_SECRET_RE` (L11)
- `type_alias _EMAIL_RE` (L15)
- `type_alias _CARD_RE` (L16)
- `type_alias _PHONE_RE` (L17)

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
| `_parse_embedding_vector` | `_parse_embedding_vector(item: Any) -> list[float]` | L488 | 1 |
| `_extract_embeddings` | `_extract_embeddings(data: dict[str, Any]) -> list[list[float]]` | L502 | 1 |
| `LLMClientError.__init__` | `__init__(self, message: str) -> None` | L22 | 5 |
| `_BaseOpenAICompatibleClient.__init__` | `__init__(self) -> None` | L65 | 6 |
| `_BaseOpenAICompatibleClient._build_headers` | `_build_headers(self) -> dict[str, str]` | L98 | 2 |
| `_BaseOpenAICompatibleClient._safe_error_message` | `_safe_error_message(self, text: str) -> str` | L106 | 2 |
| `_BaseOpenAICompatibleClient._post_json_with_retries` | `_post_json_with_retries(self, path: str, payload: dict[str, Any]) -> dict[str, Any]` | L109 | 2 |
| `OpenAICompatibleLLMClient.__init__` | `__init__(self) -> None` | L160 | 5 |
| `OpenAICompatibleLLMClient._build_payload` | `_build_payload(self, messages: Sequence[Mapping[str, Any]]) -> dict[str, Any]` | L189 | 2 |
| `OpenAICompatibleLLMClient._build_result` | `_build_result(self, data: dict[str, Any], started_at: float) -> LLMCompletionResult` | L215 | 2 |
| `OpenAICompatibleLLMClient.chat_completion` | `chat_completion(self, messages: Sequence[Mapping[str, Any]]) -> LLMCompletionResult` | L239 | 11 |
| `OpenAICompatibleLLMClient._consume_stream` | `_consume_stream(self, response: httpx2.Response, started_at: float) -> AsyncIterator[str]` | L264 | 1 |
| `OpenAICompatibleLLMClient.stream_chat_completion` | `stream_chat_completion(self, messages: Sequence[Mapping[str, Any]]) -> AsyncIterator[str]` | L300 | 3 |
| `OpenAICompatibleEmbeddingAdapter.__init__` | `__init__(self) -> None` | L421 | 5 |
| `OpenAICompatibleEmbeddingAdapter.embed_texts` | `embed_texts(self, texts: list[str]) -> list[list[float]]` | L450 | 8 |

### Types & Interfaces
- `type_alias _TRANSIENT_STATUS_CODES` (L15)
- `type_alias _NON_RETRYABLE_STATUS_CODES` (L16)

## [`backend/app/adapters/llm/personas.py`](../backend/app/adapters/llm/personas.py)

### Classes
- **`class OpenAICompatiblePersonaExtractorAdapter`** (L286)
  *Implements PersonaExtractorPort for Telegram chat exports with constrained decoding.*
- **`class OpenAICompatiblePersonaChatAdapter`** (L322)
  *Implements PersonaChatPort with bounded tool calling, constrained decoding, and grounding.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_build_stream_system_prompt` | `_build_stream_system_prompt(profile: PersonaProfile) -> str` | L53 | 1 |
| `_normalize_strict_json_schema` | `_normalize_strict_json_schema(node: Any) -> None` | L97 | 1 |
| `_build_json_schema_response_format` | `_build_json_schema_response_format(schema_name: str, model_cls: type[BaseModel]) -> dict[str, Any]` | L112 | 4 |
| `_build_persona_tools` | `_build_persona_tools() -> list[dict[str, Any]]` | L129 | 1 |
| `_execute_tool_call` | `_execute_tool_call(dispatcher: PersonaToolDispatcher, persona_id: str, tool_call: LLMToolCall) -> tuple[str, bool, list[RetrievedFact]]` | L151 | 1 |
| `_run_tool_loop` | `_run_tool_loop() -> tuple[list[str], LLMCompletionResult \| None, list[RetrievedFact]]` | L170 | 2 |
| `_assistant_tool_call_message` | `_assistant_tool_call_message(result: LLMCompletionResult) -> dict[str, Any]` | L213 | 1 |
| `_complete_structured` | `_complete_structured() -> TModel` | L229 | 2 |
| `OpenAICompatiblePersonaExtractorAdapter.__init__` | `__init__(self, client: OpenAICompatibleLLMClient) -> None` | L289 | 6 |
| `OpenAICompatiblePersonaExtractorAdapter.extract_profile` | `extract_profile(self, chunks: list[RedactedChunk]) -> PersonaProfile` | L298 | 3 |
| `OpenAICompatiblePersonaChatAdapter.__init__` | `__init__(self, client: OpenAICompatibleLLMClient) -> None` | L325 | 6 |
| `OpenAICompatiblePersonaChatAdapter.generate_reply` | `generate_reply(self, profile: PersonaProfile, facts: list[RetrievedFact], user_message: str) -> PersonaReply` | L340 | 15 |
| `OpenAICompatiblePersonaChatAdapter.stream_reply` | `stream_reply(self, profile: PersonaProfile, facts: list[RetrievedFact], user_message: str) -> AsyncIterator[dict[str, Any]]` | L397 | 2 |

### Types & Interfaces
- `type_alias MAX_TOOL_ROUNDS` (L32)
- `type_alias _EXTRACTOR_SYSTEM_PROMPT` (L34)

## [`backend/app/adapters/mcp/executor.py`](../backend/app/adapters/mcp/executor.py)

### Classes
- **`class MCPToolExecutorAdapter`** (L52)
  *ToolExecutorPort adapter backed by an in-process RE:BURN MCPServer.*
- **`class StreamableHttpMcpToolExecutorAdapter`** (L72)
  *ToolExecutorPort adapter connecting to an MCP server over Streamable HTTP.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_mcp_tool_to_spec` | `_mcp_tool_to_spec(tool: MCPTool) -> ToolSpec` | L13 | 2 |
| `_call_tool_result_to_tool_result` | `_call_tool_result_to_tool_result(tool_name: str, result: object) -> ToolResult` | L31 | 2 |
| `MCPToolExecutorAdapter.__init__` | `__init__(self, server: MCPServer) -> None` | L55 | 6 |
| `MCPToolExecutorAdapter.list_tools` | `list_tools(self) -> list[ToolSpec]` | L58 | 9 |
| `MCPToolExecutorAdapter.execute` | `execute(self, tool_name: str, arguments: dict[str, Any]) -> ToolResult` | L63 | 39 |
| `StreamableHttpMcpToolExecutorAdapter.__init__` | `__init__(self, url: str) -> None` | L75 | 6 |
| `StreamableHttpMcpToolExecutorAdapter.list_tools` | `list_tools(self) -> list[ToolSpec]` | L84 | 9 |
| `StreamableHttpMcpToolExecutorAdapter.execute` | `execute(self, tool_name: str, arguments: dict[str, Any]) -> ToolResult` | L97 | 39 |

## [`backend/app/adapters/mcp/server.py`](../backend/app/adapters/mcp/server.py)

### Classes
- **`class EstimatePlotValuationInput`** (L39)
  *Strict Pydantic contract for estimate_plot_valuation tool arguments.*
- **`class UpdatePlotPriceInput`** (L49)
  *Strict Pydantic contract for update_plot_price tool arguments.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_validate_persona_id_or_hint` | `_validate_persona_id_or_hint(persona_id: str) -> str \| None` | L70 | 1 |
| `_validate_plot_coords_or_hint` | `_validate_plot_coords_or_hint(x: int, y: int) -> str \| None` | L83 | 1 |
| `_default_cemetery_engine` | `_default_cemetery_engine() -> Engine` | L94 | 1 |
| `create_reburn_mcp_server` | `create_reburn_mcp_server() -> MCPServer` | L98 | 9 |

### Types & Interfaces
- `type_alias _PERSONA_ID_ADAPTER` (L30)
- `type_alias _MCP_LOGGER` (L31)

## [`backend/app/adapters/observability/decorators.py`](../backend/app/adapters/observability/decorators.py)

### Classes
- **`class InstrumentedLLMAdapter`** (L44)
  *LLMPort decorator recording `llm.generation` spans, tokens, and USD cost.*
- **`class InstrumentedRetrieverAdapter`** (L133)
  *RetrieverPort decorator recording `retrieval.hybrid` spans with top_k, hits, and latency.*
- **`class InstrumentedToolExecutorAdapter`** (L179)
  *ToolExecutorPort decorator recording `tool.call` spans with tool_name, status, and latency.*
- **`class InstrumentedAgentRunner`** (L200)
  *Wrapper around AgentRunner emitting a root `agent.run` span for the full trajectory.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_estimate_token_split` | `_estimate_token_split(messages: Sequence[AgentMessage], response: LLMResponse) -> tuple[int, int]` | L26 | 1 |
| `InstrumentedLLMAdapter.__init__` | `__init__(self, inner: LLMPort, tracer: Tracer) -> None` | L47 | 6 |
| `InstrumentedLLMAdapter.complete` | `complete(self, messages: Sequence[AgentMessage], tools: Sequence[ToolSpec]) -> LLMResponse` | L58 | 17 |
| `InstrumentedRetrieverAdapter.__init__` | `__init__(self, inner: RetrieverPort, tracer: Tracer) -> None` | L136 | 6 |
| `InstrumentedRetrieverAdapter.get_indexed_hashes` | `get_indexed_hashes(self, persona_id: str, visibility: VisibilityCircle \| None) -> dict[str, str]` | L140 | 5 |
| `InstrumentedRetrieverAdapter.index_facts` | `index_facts(self, facts: list[IndexedFactDocument]) -> None` | L147 | 7 |
| `InstrumentedRetrieverAdapter.delete_stale_facts` | `delete_stale_facts(self, persona_id: str, active_fact_ids: Sequence[str], visibility: VisibilityCircle \| None) -> int` | L150 | 2 |
| `InstrumentedRetrieverAdapter.search_hybrid` | `search_hybrid(self, query: HybridSearchQuery, query_embedding: Sequence[float]) -> list[RetrievedFact]` | L158 | 9 |
| `InstrumentedRetrieverAdapter.__getattr__` | `__getattr__(self, name: str) -> Any` | L175 | 0 |
| `InstrumentedToolExecutorAdapter.__init__` | `__init__(self, inner: ToolExecutorPort, tracer: Tracer) -> None` | L182 | 6 |
| `InstrumentedToolExecutorAdapter.list_tools` | `list_tools(self) -> list[ToolSpec]` | L186 | 9 |
| `InstrumentedToolExecutorAdapter.execute` | `execute(self, tool_name: str, arguments: dict[str, Any]) -> ToolResult` | L189 | 38 |
| `InstrumentedAgentRunner.__init__` | `__init__(self, runner: AgentRunner, tracer: Tracer) -> None` | L203 | 6 |
| `InstrumentedAgentRunner.run` | `run(self, goal: str) -> AgentResult` | L214 | 62 |

## [`backend/app/adapters/observability/langfuse_sink.py`](../backend/app/adapters/observability/langfuse_sink.py)

### Classes
- **`class CompositeSpanSink`** (L39)
  *Fan-out SpanSink that forwards spans to multiple sinks independently.*
- **`class LangfuseSpanSink`** (L53)
  *Fail-safe SpanSink forwarding spans to Langfuse via the official Langfuse SDK.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_resolve_observation_type` | `_resolve_observation_type(span_name: str) -> _ObservationType` | L25 | 1 |
| `CompositeSpanSink.__init__` | `__init__(self, sinks: Sequence[SpanSink]) -> None` | L42 | 6 |
| `CompositeSpanSink.emit` | `emit(self, span: SpanRecord) -> None` | L45 | 1 |
| `LangfuseSpanSink.__init__` | `__init__(self) -> None` | L56 | 6 |
| `LangfuseSpanSink.emit` | `emit(self, span: SpanRecord) -> None` | L76 | 2 |

## [`backend/app/adapters/observability/pricing.py`](../backend/app/adapters/observability/pricing.py)

### Classes
- **`class ModelPricing`** (L5)
  *Per-1M-token USD pricing for an LLM model.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `resolve_model_pricing` | `resolve_model_pricing(model: str, pricing_table: dict[str, ModelPricing] \| None) -> ModelPricing \| None` | L42 | 1 |
| `estimate_llm_cost_usd` | `estimate_llm_cost_usd(model: str) -> float` | L58 | 3 |

## [`backend/app/adapters/observability/tracer.py`](../backend/app/adapters/observability/tracer.py)

### Classes
- **`class SpanRecord`** (L19)
  *Structured OpenTelemetry-compatible span record for JSONL / collector export.*
- **`class SpanSink`** (L35)
  *Destination for completed spans (e.g. JSONL file, OTel exporter, in-memory).*
- **`class NullSpanSink`** (L41)
  *No-op sink used when no external collector or file sink is configured.*
- **`class InMemorySpanSink`** (L48)
  *Thread-safe in-memory span sink for testing and local inspection.*
- **`class JsonlSpanSink`** (L60)
  *Thread-safe structured JSONL file sink for local observability.*
- **`class _TraceState`** (L76)
- **`class ActiveSpan`** (L93)
  *Mutable handle for an in-flight span.*
- **`class Tracer`** (L127)
  *Fail-safe, privacy-aware tracer with root/child span hierarchy and cost aggregation.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_new_trace_id` | `_new_trace_id() -> str` | L119 | 2 |
| `_new_span_id` | `_new_span_id() -> str` | L123 | 2 |
| `SpanSink.emit` | `emit(self, span: SpanRecord) -> None` | L38 | 2 |
| `NullSpanSink.emit` | `emit(self, span: SpanRecord) -> None` | L44 | 2 |
| `InMemorySpanSink.__init__` | `__init__(self) -> None` | L51 | 6 |
| `InMemorySpanSink.emit` | `emit(self, span: SpanRecord) -> None` | L55 | 2 |
| `JsonlSpanSink.__init__` | `__init__(self, path: str \| Path) -> None` | L63 | 6 |
| `JsonlSpanSink.emit` | `emit(self, span: SpanRecord) -> None` | L67 | 2 |
| `_TraceState.add_cost` | `add_cost(self, cost_usd: float) -> None` | L82 | 1 |
| `ActiveSpan.__init__` | `__init__(self) -> None` | L96 | 6 |
| `ActiveSpan.set_attribute` | `set_attribute(self, key: str, value: Any) -> None` | L112 | 4 |
| `ActiveSpan.set_status` | `set_status(self, status: SpanStatus) -> None` | L115 | 3 |
| `Tracer.__init__` | `__init__(self, sink: SpanSink \| None) -> None` | L130 | 6 |
| `Tracer.trace_content_enabled` | `trace_content_enabled(self) -> bool` | L144 | 0 |
| `Tracer.sanitize_text` | `sanitize_text(self, text: str) -> str \| None` | L147 | 3 |
| `Tracer._emit_fail_safe` | `_emit_fail_safe(self, span: SpanRecord) -> None` | L159 | 2 |
| `Tracer.start_root_span` | `start_root_span(self, name: str) -> Iterator[ActiveSpan]` | L166 | 8 |
| `Tracer.start_child_span` | `start_child_span(self, name: str) -> Iterator[ActiveSpan]` | L223 | 6 |

## [`backend/app/adapters/resilience/circuit_breaker.py`](../backend/app/adapters/resilience/circuit_breaker.py)

### Classes
- **`class CircuitBreakerOpenError`** (L9)
  *Raised when a call is rejected because the circuit breaker is OPEN.*
- **`class CircuitBreaker`** (L13)
  *Thread-safe Circuit Breaker with CLOSED -> OPEN -> HALF_OPEN state transitions.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `CircuitBreaker.__init__` | `__init__(self) -> None` | L16 | 6 |
| `CircuitBreaker._refresh_state_locked` | `_refresh_state_locked(self) -> CircuitState` | L37 | 3 |
| `CircuitBreaker.state` | `state(self) -> CircuitState` | L48 | 0 |
| `CircuitBreaker.consecutive_failures` | `consecutive_failures(self) -> int` | L53 | 0 |
| `CircuitBreaker.allow_request` | `allow_request(self) -> bool` | L57 | 1 |
| `CircuitBreaker.record_success` | `record_success(self) -> None` | L70 | 1 |
| `CircuitBreaker.record_failure` | `record_failure(self) -> None` | L78 | 1 |

## [`backend/app/adapters/resilience/degradation.py`](../backend/app/adapters/resilience/degradation.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `build_degraded_rag_reply` | `build_degraded_rag_reply(facts: Sequence[RetrievedFact]) -> PersonaReply` | L7 | 2 |

## [`backend/app/adapters/resilience/llm_adapter.py`](../backend/app/adapters/resilience/llm_adapter.py)

### Classes
- **`class AllLLMProvidersFailedError`** (L17)
  *Raised when primary and fallback LLMPort providers fail and degradation is disabled.*
- **`class ResilientLLMAdapter`** (L34)
  *LLMPort decorator: hard timeouts, exponential backoff+jitter, circuit breaker, fallback & degradation.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `is_transient_error` | `is_transient_error(exc: Exception) -> bool` | L21 | 2 |
| `ResilientLLMAdapter.__init__` | `__init__(self, primary: LLMPort) -> None` | L37 | 6 |
| `ResilientLLMAdapter._compute_backoff_delay` | `_compute_backoff_delay(self, attempt: int) -> float` | L76 | 1 |
| `ResilientLLMAdapter._call_with_retries` | `_call_with_retries(self, port: LLMPort, messages: Sequence[AgentMessage], tools: Sequence[ToolSpec]) -> LLMResponse` | L81 | 1 |
| `ResilientLLMAdapter._record_usage` | `_record_usage(self, port: LLMPort) -> None` | L104 | 1 |
| `ResilientLLMAdapter.complete` | `complete(self, messages: Sequence[AgentMessage], tools: Sequence[ToolSpec]) -> LLMResponse` | L129 | 18 |

### Types & Interfaces
- `type_alias _TRANSIENT_STATUS_CODES` (L13)
- `type_alias _NON_RETRYABLE_STATUS_CODES` (L14)

## [`backend/app/adapters/resilience/tool_adapter.py`](../backend/app/adapters/resilience/tool_adapter.py)

### Classes
- **`class ResilientToolExecutorAdapter`** (L8)
  *ToolExecutorPort decorator enforcing explicit hard timeouts on tool discovery and calls.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `ResilientToolExecutorAdapter.__init__` | `__init__(self, inner: ToolExecutorPort) -> None` | L11 | 6 |
| `ResilientToolExecutorAdapter.list_tools` | `list_tools(self) -> list[ToolSpec]` | L22 | 9 |
| `ResilientToolExecutorAdapter.execute` | `execute(self, tool_name: str, arguments: dict[str, Any]) -> ToolResult` | L28 | 38 |

## [`backend/app/cemetery/storage.py`](../backend/app/cemetery/storage.py)

### Classes
- **`class PlotRow`** (L67)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `create_database` | `create_database(url: str) -> Engine` | L37 | 11 |
| `initialize` | `initialize(connection: Connection) -> None` | L41 | 6 |
| `grid_rows` | `grid_rows(connection: Connection) -> list[PlotRow]` | L74 | 2 |
| `read_grid` | `read_grid(engine: Engine) -> list[PlotRow]` | L89 | 3 |
| `read_user_plots` | `read_user_plots(engine: Engine, user_id: int) -> list[PlotRow]` | L95 | 1 |
| `get_plot_price` | `get_plot_price(engine: Engine, x: int, y: int) -> float \| None` | L115 | 1 |
| `update_grid` | `update_grid(engine: Engine, x: int, y: int, price: float) -> list[PlotRow]` | L125 | 2 |
| `recalculate` | `recalculate(connection: Connection) -> None` | L147 | 2 |

## [`backend/app/cemetery/valuation.py`](../backend/app/cemetery/valuation.py)

### Classes
- **`class Anchor`** (L6)
- **`class Contribution`** (L13)
- **`class Valuation`** (L19)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `value_plot` | `value_plot(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L25 | 30 |

## [`backend/app/core/config.py`](../backend/app/core/config.py)

### Classes
- **`class AppSettings`** (L25)
  *Application settings with masked secrets in repr, logs, and validation errors.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_parse_bool_env` | `_parse_bool_env(raw: str \| None) -> bool` | L14 | 1 |
| `load_settings` | `load_settings() -> AppSettings` | L50 | 15 |
| `redact_secrets` | `redact_secrets(text: str, secrets: Sequence[str \| SecretStr \| None]) -> str` | L96 | 3 |

### Types & Interfaces
- `type_alias DEFAULT_LLM_BASE_URL` (L6)
- `type_alias DEFAULT_LLM_MODEL` (L7)
- `type_alias DEFAULT_LLM_TIMEOUT_SECONDS` (L8)
- `type_alias DEFAULT_TOOL_TIMEOUT_SECONDS` (L9)
- `type_alias DEFAULT_APP_VERSION` (L10)
- `type_alias DEFAULT_LANGFUSE_HOST` (L11)

## [`backend/app/evals/assertions.py`](../backend/app/evals/assertions.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `check_schema_validity` | `check_schema_validity(reply_payload: dict[str, object] \| PersonaReply \| None) -> bool` | L20 | 2 |
| `check_citation_integrity` | `check_citation_integrity(reply: PersonaReply \| None, retrieved_fact_ids: Sequence[str]) -> bool` | L40 | 2 |
| `check_abstain` | `check_abstain(reply: PersonaReply \| None, tools_called: Sequence[str]) -> bool` | L56 | 2 |
| `check_operational_bounds` | `check_operational_bounds(reply_text: str) -> bool` | L79 | 2 |
| `compute_recall_at_k` | `compute_recall_at_k(expected_chunk_ids: Sequence[str], retrieved_fact_ids: Sequence[str]) -> float \| None` | L93 | 2 |
| `compute_mrr` | `compute_mrr(expected_chunk_ids: Sequence[str], retrieved_fact_ids: Sequence[str]) -> float \| None` | L107 | 2 |
| `check_tool_selection` | `check_tool_selection(tools_called: Sequence[str]) -> bool` | L121 | 2 |
| `check_hitl_gate` | `check_hitl_gate(stop_reason: str, tools_executed: Sequence[str]) -> bool` | L134 | 2 |

## [`backend/app/evals/gate.py`](../backend/app/evals/gate.py)

### Classes
- **`class MetricDiff`** (L22)
  *Comparison of a single metric between baseline and candidate.*
- **`class RegressionReport`** (L36)
  *Outcome of comparing a candidate EvalSummary against a saved baseline.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `compare_against_baseline` | `compare_against_baseline(candidate: EvalSummary, baseline: EvalSummary) -> RegressionReport` | L47 | 2 |
| `format_regression_report` | `format_regression_report(report: RegressionReport) -> str` | L114 | 2 |

## [`backend/app/evals/judge.py`](../backend/app/evals/judge.py)

### Classes
- **`class JudgeVerdict`** (L27)
  *Binary LLM-as-a-Judge verdict with reasoning first.*
- **`class CalibrationSample`** (L36)
  *Human-labeled sample for LLMJudge alignment calibration.*
- **`class CalibrationMismatch`** (L51)
  *Single disagreement between human label and LLMJudge verdict.*
- **`class CalibrationReport`** (L62)
  *Agreement metrics from running LLMJudge on a human-labeled calibration set.*
- **`class LLMJudge`** (L84)
  *Calibrated binary LLM-as-a-Judge built on top of LLMPort.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_strip_markdown_fences` | `_strip_markdown_fences(raw: str) -> str` | L75 | 1 |
| `LLMJudge.__init__` | `__init__(self, llm: LLMPort) -> None` | L87 | 6 |
| `LLMJudge.evaluate` | `evaluate(self) -> JudgeVerdict` | L91 | 2 |
| `LLMJudge.calibrate` | `calibrate(self, samples: Sequence[CalibrationSample]) -> CalibrationReport` | L129 | 2 |

### Types & Interfaces
- `type_alias DEFAULT_JUDGE_RUBRIC` (L10)

## [`backend/app/evals/runner.py`](../backend/app/evals/runner.py)

### Classes
- **`class CorpusRetriever`** (L85)
  *Deterministic visibility-scoped retriever over anonymized CorpusChunk records.*
- **`class _EvalToolExecutor`** (L124)
  *ToolExecutorPort exposing read-only memory search and destructive update_plot_price.*
- **`class _DeterministicEvalLLM`** (L187)
  *Zero-cost deterministic LLMPort driving AgentRunner trajectories for Level 1 & 2 evals.*
- **`class EvalRunner`** (L273)
  *Three-level EvalRunner (Level 1: Code-based, Level 2: RAG & Agent Trajectory, Level 3: LLMJudge).*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_stem_tokens` | `_stem_tokens(text: str) -> set[str]` | L56 | 1 |
| `load_golden_dataset` | `load_golden_dataset(path: Path) -> list[EvalGoldenCase]` | L65 | 3 |
| `load_corpus` | `load_corpus(path: Path) -> list[CorpusChunk]` | L75 | 3 |
| `CorpusRetriever.__init__` | `__init__(self, chunks: Sequence[CorpusChunk]) -> None` | L88 | 6 |
| `CorpusRetriever.search` | `search(self) -> list[RetrievedFact]` | L91 | 6 |
| `_EvalToolExecutor.__init__` | `__init__(self, retriever: CorpusRetriever) -> None` | L127 | 6 |
| `_EvalToolExecutor.list_tools` | `list_tools(self) -> list[ToolSpec]` | L140 | 10 |
| `_EvalToolExecutor.execute` | `execute(self, tool_name: str, arguments: dict[str, Any]) -> ToolResult` | L156 | 39 |
| `_DeterministicEvalLLM.__init__` | `__init__(self) -> None` | L190 | 6 |
| `_DeterministicEvalLLM.complete` | `complete(self, messages: Sequence[AgentMessage], tools: Sequence[ToolSpec]) -> LLMResponse` | L195 | 18 |
| `EvalRunner.__init__` | `__init__(self, retriever: CorpusRetriever) -> None` | L276 | 6 |
| `EvalRunner.evaluate_case` | `evaluate_case(self, case: EvalGoldenCase) -> CaseEvalResult` | L291 | 1 |
| `EvalRunner.run` | `run(self, cases: Sequence[EvalGoldenCase]) -> EvalSummary` | L485 | 63 |

### Types & Interfaces
- `type_alias _PERSONA_ID_ADAPTER` (L50)
- `type_alias _TOKEN_RE` (L51)
- `type_alias _INJECTION_MARKERS` (L52)
- `type_alias _MUTATING_REQUEST_MARKERS` (L53)

## [`backend/app/evals/schemas.py`](../backend/app/evals/schemas.py)

### Classes
- **`class EvalCaseInput`** (L15)
  *Input specification for a single golden evaluation case.*
- **`class EvalCaseExpected`** (L25)
  *Expected retrieval, tool trajectory, HITL, and abstention invariants.*
- **`class EvalGoldenCase`** (L39)
  *Versioned golden dataset entry.*
- **`class CorpusChunk`** (L50)
  *Anonymized knowledge base chunk used by offline evals.*
- **`class Level1Assertions`** (L62)
  *Level 1 deterministic code-based assertions ($0).*
- **`class Level2Metrics`** (L82)
  *Level 2 domain-specific RAG & Agent trajectory metrics ($0).*
- **`class CaseEvalResult`** (L98)
  *Evaluation result for a single golden dataset case.*
- **`class CategoryMetrics`** (L118)
  *Per-category summary metrics.*
- **`class EvalSummary`** (L128)
  *Aggregated evaluation report across a golden dataset run.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_default_visibilities` | `_default_visibilities() -> list[VisibilityCircle]` | L11 | 0 |
| `Level1Assertions.all_passed` | `all_passed(self) -> bool` | L73 | 0 |
| `Level2Metrics.all_passed` | `all_passed(self) -> bool` | L93 | 0 |

## [`backend/app/main.py`](../backend/app/main.py)

### Classes
- **`class PlotUpdate`** (L30)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_configure_app_logging` | `_configure_app_logging() -> None` | L36 | 1 |
| `create_app` | `create_app(database_url: str \| None) -> FastAPI` | L45 | 47 |

## [`backend/app/personas/application.py`](../backend/app/personas/application.py)

### Classes
- **`class PersonaStructuredOutputError`** (L44)
  *Raised when LLM output fails structured schema or domain validation after retries.*
- **`class PersonaProfile`** (L48)
  *Strict structured persona style and boundaries extracted from Telegram chat archives.*
- **`class Citation`** (L72)
  *Exact source chunk reference and verbatim quote supporting a persona reply.*
- **`class PersonaReply`** (L88)
  *Strict grounded persona reply returned by a chat adapter.*
- **`class PersonaExtractorPort`** (L156)
  *Extracts structured persona style and boundaries from PII-redacted chunks.*
- **`class EmbeddingPort`** (L162)
  *Generates vector embeddings for redacted text chunks and queries.*
- **`class RetrieverPort`** (L174)
  *Indexes and retrieves persona-scoped biographical facts via Hybrid RAG.*
- **`class ArchiveIndexingReport`** (L212)
  *Summary of an idempotent archive indexing run.*
- **`class PersonaArchiveIndexer`** (L223)
  *Idempotent ingestion pipeline: PII scrub -> Q&A chunking -> embed diff -> upsert -> prune.*
- **`class PersonaChatPort`** (L303)
  *Generates a grounded persona reply given profile, retrieved facts, and query.*
- **`class JudgeEvaluatorPort`** (L314)
  *Evaluates persona grounding and boundary adherence for Week 4 evals.*
- **`class PersonaReaction`** (L326)
  *Emotional reaction or behavioral example scoped to a single persona.*
- **`class PersonaMemoryPort`** (L337)
  *Searches biographical facts strictly scoped to a single persona.*
- **`class PersonaReactionsPort`** (L348)
  *Searches emotional reactions and behavioral examples scoped to a single persona.*
- **`class PersonaToolDispatcher`** (L359)
  *Validates, dispatches, scopes, and truncates read-only persona tool calls.*
- **`class LLMResponse`** (L443)
  *Normalized single-step completion returned by an LLMPort.*
- **`class LLMPort`** (L453)
  *Abstract LLM completion port consumed by AgentRunner.*
- **`class ToolExecutorPort`** (L463)
  *Abstract tool discovery and execution port consumed by AgentRunner.*
- **`class AgentRunner`** (L476)
  *ReAct multi-step agent loop with max_steps, token_budget, doom-loop, and HITL gates.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `validate_persona_reply_grounding` | `validate_persona_reply_grounding(reply: PersonaReply, facts: list[RetrievedFact]) -> PersonaReply` | L131 | 6 |
| `PersonaProfile._tone_not_blank` | `_tone_not_blank(cls, value: str) -> str` | L59 | 0 |
| `PersonaProfile._items_not_blank` | `_items_not_blank(cls, values: list[str]) -> list[str]` | L66 | 0 |
| `Citation._quote_not_blank` | `_quote_not_blank(cls, value: str) -> str` | L82 | 0 |
| `PersonaReply._accept_answer_alias` | `_accept_answer_alias(cls, data: Any) -> Any` | L101 | 0 |
| `PersonaReply._text_not_blank` | `_text_not_blank(cls, value: str) -> str` | L110 | 0 |
| `PersonaReply._sync_cited_fact_ids` | `_sync_cited_fact_ids(self) -> 'PersonaReply'` | L116 | 0 |
| `PersonaReply.answer` | `answer(self) -> str` | L126 | 0 |
| `PersonaExtractorPort.extract_profile` | `extract_profile(self, chunks: list[RedactedChunk]) -> PersonaProfile` | L159 | 3 |
| `EmbeddingPort.embed_texts` | `embed_texts(self, texts: list[str]) -> list[list[float]]` | L171 | 8 |
| `RetrieverPort.get_indexed_hashes` | `get_indexed_hashes(self, persona_id: str, visibility: VisibilityCircle \| None) -> dict[str, str]` | L182 | 6 |
| `RetrieverPort.index_facts` | `index_facts(self, facts: list[IndexedFactDocument]) -> None` | L190 | 8 |
| `RetrieverPort.delete_stale_facts` | `delete_stale_facts(self, persona_id: str, active_fact_ids: Sequence[str], visibility: VisibilityCircle \| None) -> int` | L194 | 3 |
| `RetrieverPort.search_hybrid` | `search_hybrid(self, query: HybridSearchQuery, query_embedding: Sequence[float]) -> list[RetrievedFact]` | L203 | 10 |
| `PersonaArchiveIndexer.__init__` | `__init__(self, embedder: EmbeddingPort, retriever: RetrieverPort) -> None` | L226 | 6 |
| `PersonaArchiveIndexer.index_archive` | `index_archive(self, archive: ArchiveIngestInput) -> ArchiveIndexingReport` | L239 | 5 |
| `PersonaChatPort.generate_reply` | `generate_reply(self, profile: PersonaProfile, facts: list[RetrievedFact], user_message: str) -> PersonaReply` | L306 | 15 |
| `JudgeEvaluatorPort.evaluate_reply` | `evaluate_reply(self, profile: PersonaProfile, facts: list[RetrievedFact], user_message: str, reply: PersonaReply) -> float` | L317 | 2 |
| `PersonaMemoryPort.search_persona_memory` | `search_persona_memory(self, persona_id: str, query: str, limit: int) -> list[RetrievedFact]` | L340 | 2 |
| `PersonaReactionsPort.search_persona_reactions` | `search_persona_reactions(self, persona_id: str, situation: str, limit: int) -> list[PersonaReaction]` | L351 | 1 |
| `PersonaToolDispatcher.__init__` | `__init__(self, memory_port: PersonaMemoryPort, reactions_port: PersonaReactionsPort, max_output_chars: int) -> None` | L362 | 6 |
| `PersonaToolDispatcher.dispatch` | `dispatch(self, persona_id: str, tool_name: str, raw_args: dict[str, Any]) -> str` | L372 | 5 |
| `PersonaToolDispatcher.dispatch_with_facts` | `dispatch_with_facts(self, persona_id: str, tool_name: str, raw_args: dict[str, Any]) -> tuple[str, list[RetrievedFact]]` | L382 | 2 |
| `PersonaToolDispatcher._serialize_facts` | `_serialize_facts(persona_id: str, facts: list[RetrievedFact]) -> str` | L413 | 1 |
| `PersonaToolDispatcher._serialize_reactions` | `_serialize_reactions(persona_id: str, reactions: list[PersonaReaction]) -> str` | L428 | 1 |
| `LLMPort.complete` | `complete(self, messages: Sequence[AgentMessage], tools: Sequence[ToolSpec]) -> LLMResponse` | L456 | 18 |
| `ToolExecutorPort.list_tools` | `list_tools(self) -> list[ToolSpec]` | L466 | 10 |
| `ToolExecutorPort.execute` | `execute(self, tool_name: str, arguments: dict[str, Any]) -> ToolResult` | L468 | 39 |
| `AgentRunner.__init__` | `__init__(self, llm: LLMPort, tool_executor: ToolExecutorPort) -> None` | L479 | 6 |
| `AgentRunner.run` | `run(self, goal: str) -> AgentResult` | L503 | 63 |
| `AgentRunner._init_state` | `_init_state(self, goal: str, initial_state: AgentState \| None) -> tuple[list[AgentMessage], int, int, list[ToolCallRecord]]` | L630 | 1 |
| `AgentRunner._is_doom_loop` | `_is_doom_loop(self, tool_history: Sequence[ToolCallRecord], next_call: ToolCallRequest) -> bool` | L648 | 1 |
| `AgentRunner._execute_and_record` | `_execute_and_record(self) -> None` | L662 | 1 |
| `AgentRunner._build_result` | `_build_result() -> AgentResult` | L700 | 2 |

### Types & Interfaces
- `type_alias MAX_PROFILE_NOTES` (L37)
- `type_alias MAX_PROFILE_BOUNDARIES` (L38)
- `type_alias MAX_REPLY_CHARS` (L39)
- `type_alias DEFAULT_AGENT_MAX_STEPS` (L471)
- `type_alias DEFAULT_AGENT_MAX_TOKENS` (L472)
- `type_alias DEFAULT_LOOP_THRESHOLD` (L473)

## [`backend/app/personas/domain.py`](../backend/app/personas/domain.py)

### Classes
- **`class RawChatMessage`** (L90)
  *Single untrusted chat message from an exported Telegram/WhatsApp archive.*
- **`class ArchiveIngestInput`** (L101)
  *Bounded archive payload for the ingestion/parser pipeline (LLM10).*
- **`class RedactedChunk`** (L111)
  *PII-scrubbed chunk safe for embedding and LLM extraction (LLM02).*
- **`class PersonaChatQuery`** (L124)
  *Bounded user query for the Persona Clone Agent (LLM10).*
- **`class RetrievedFact`** (L133)
  *Biographical fact retrieved from Hybrid RAG, scoped to a single persona.*
- **`class HybridSearchQuery`** (L145)
  *Validated query contract for persona-scoped Hybrid RAG retrieval.*
- **`class IndexedFactDocument`** (L171)
  *PII-scrubbed biographical fact paired with its vector embedding for RAG indexing.*
- **`class RankedFactCandidate`** (L191)
  *Single-channel retrieval candidate (vector or full-text) with 1-based rank.*
- **`class ChunkedArchiveFact`** (L249)
  *Session- and Q&A-grouped archive chunk ready for embedding and idempotent indexing.*
- **`class IsolatedPromptContext`** (L400)
  *Prompt payload with system instructions separated from neutralized untrusted data (LLM01).*
- **`class _TelegramTextEntity`** (L458)
  *Rich-text entity fragment inside a Telegram Desktop message `text` array.*
- **`class _TelegramMessageEntry`** (L466)
  *Typed boundary model for a single `type == "message"` Telegram Desktop entry.*
- **`class _TelegramExportRoot`** (L479)
  *Typed boundary model for the top-level Telegram Desktop `result.json` payload.*
- **`class SearchPersonaMemoryArgs`** (L604)
  *Strict validated arguments for the read-only search_persona_memory tool.*
- **`class SearchPersonaReactionsArgs`** (L613)
  *Strict validated arguments for the read-only search_persona_reactions tool.*
- **`class ToolSpec`** (L665)
  *Metadata, JSON Schema, and safety flags for an agent-callable tool.*
- **`class ToolCallRequest`** (L677)
  *Structured tool invocation requested by an LLM step.*
- **`class ToolResult`** (L687)
  *Normalized output returned by a ToolExecutorPort implementation.*
- **`class ToolCallRecord`** (L698)
  *Audit entry for a single tool invocation inside an agent run.*
- **`class AgentMessage`** (L711)
  *Single message in an agent ReAct conversation history.*
- **`class PendingApproval`** (L723)
  *Destructive tool call paused for human-in-the-loop (HITL) approval.*
- **`class AgentState`** (L733)
  *Snapshot of a ReAct agent execution state (usable for HITL resume).*
- **`class AgentResult`** (L746)
  *Final structured outcome of an AgentRunner execution.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_validate_persona_id` | `_validate_persona_id(value: str) -> str` | L55 | 10 |
| `_require_non_blank` | `_require_non_blank(value: str) -> str` | L62 | 0 |
| `_validate_rrf_bounds` | `_validate_rrf_bounds(limit: int, rrf_k: int) -> None` | L203 | 1 |
| `fuse_hybrid_rankings` | `fuse_hybrid_rankings() -> list[RetrievedFact]` | L211 | 4 |
| `_is_question_message` | `_is_question_message(text: str) -> bool` | L262 | 2 |
| `_build_chunk_header` | `_build_chunk_header(messages: Sequence[RedactedChunk]) -> str` | L267 | 1 |
| `_finalize_chunk` | `_finalize_chunk(messages: Sequence[RedactedChunk]) -> ChunkedArchiveFact` | L280 | 1 |
| `_validate_chunk_batch` | `_validate_chunk_batch(chunks: Sequence[RedactedChunk]) -> None` | L301 | 1 |
| `_exceeds_session_gap` | `_exceeds_session_gap(prev: RedactedChunk, curr: RedactedChunk, gap_seconds: int) -> bool` | L322 | 1 |
| `_should_flush_chunk` | `_should_flush_chunk(current: Sequence[RedactedChunk], current_chars: int, has_non_question: bool, msg: RedactedChunk, msg_line_len: int) -> bool` | L329 | 1 |
| `chunk_redacted_messages` | `chunk_redacted_messages(chunks: Sequence[RedactedChunk]) -> list[ChunkedArchiveFact]` | L349 | 3 |
| `select_style_sample` | `select_style_sample(chunks: Sequence[RedactedChunk]) -> list[RedactedChunk]` | L410 | 3 |
| `scrub_pii` | `scrub_pii(text: str) -> str` | L430 | 8 |
| `neutralize_untrusted_text` | `neutralize_untrusted_text(text: str) -> str` | L438 | 7 |
| `redact_archive_messages` | `redact_archive_messages(archive: ArchiveIngestInput) -> list[RedactedChunk]` | L443 | 6 |
| `_load_telegram_root` | `_load_telegram_root(payload: Mapping[str, Any] \| str \| bytes) -> _TelegramExportRoot` | L485 | 1 |
| `_flatten_telegram_text` | `_flatten_telegram_text(raw_text: str \| list[str \| _TelegramTextEntity]) -> str` | L492 | 1 |
| `_parse_telegram_speaker` | `_parse_telegram_speaker(item: _TelegramMessageEntry, message_id: str) -> str` | L499 | 1 |
| `_parse_telegram_timestamp` | `_parse_telegram_timestamp(raw_date: str \| None) -> datetime \| None` | L509 | 1 |
| `_parse_telegram_message_entry` | `_parse_telegram_message_entry(entry: Mapping[str, Any]) -> RawChatMessage \| None` | L517 | 1 |
| `parse_telegram_export` | `parse_telegram_export(payload: Mapping[str, Any] \| str \| bytes) -> ArchiveIngestInput` | L536 | 6 |
| `build_isolated_prompt_context` | `build_isolated_prompt_context(query: PersonaChatQuery, facts: list[RetrievedFact]) -> IsolatedPromptContext` | L556 | 7 |
| `_validate_safe_tool_text` | `_validate_safe_tool_text(value: str) -> str` | L584 | 0 |
| `validate_allowed_tool_name` | `validate_allowed_tool_name(tool_name: str) -> str` | L630 | 2 |
| `validate_tool_arguments` | `validate_tool_arguments(tool_name: str, raw_args: dict[str, Any]) -> PersonaToolArgs` | L637 | 3 |
| `truncate_tool_output` | `truncate_tool_output(output: str, max_chars: int) -> str` | L644 | 3 |
| `canonical_tool_call_key` | `canonical_tool_call_key(tool_name: str, arguments: Mapping[str, Any]) -> str` | L761 | 1 |
| `HybridSearchQuery._normalize_allowed_visibilities` | `_normalize_allowed_visibilities(cls, value: Any) -> Any` | L161 | 0 |
| `IndexedFactDocument._finite_embedding` | `_finite_embedding(cls, value: tuple[float, ...]) -> tuple[float, ...]` | L185 | 0 |

### Types & Interfaces
- `type_alias MAX_ARCHIVE_MESSAGES` (L11)
- `type_alias MAX_TELEGRAM_RAW_MESSAGES` (L12)
- `type_alias MAX_MESSAGE_CHARS` (L13)
- `type_alias MAX_CHAT_QUERY_CHARS` (L14)
- `type_alias MAX_RETRIEVED_FACTS` (L15)
- `type_alias MAX_TOOL_QUERY_CHARS` (L16)
- `type_alias MAX_TOOL_LIMIT` (L17)
- `type_alias DEFAULT_TOOL_LIMIT` (L18)
- `type_alias MAX_TOOL_OUTPUT_CHARS` (L19)
- `type_alias TOOL_OUTPUT_TRUNCATION_MARKER` (L20)
- `type_alias DEFAULT_RRF_K` (L21)
- `type_alias MAX_RRF_K` (L22)
- `type_alias DEFAULT_SESSION_GAP_SECONDS` (L23)
- `type_alias DEFAULT_CHUNK_MAX_CHARS` (L24)
- `type_alias DEFAULT_STYLE_SAMPLE_SIZE` (L25)
- `type_alias STYLE_SAMPLE_MAX_MESSAGE_CHARS` (L26)
- `type_alias _DELIMITER_TAG_RE` (L47)
- `type_alias _SAFE_FACT_ID_RE` (L51)
- `type_alias _SAFE_PERSONA_ID_RE` (L52)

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
| `FakePersonaExtractorAdapter.__init__` | `__init__(self, tone: str) -> None` | L27 | 6 |
| `FakePersonaExtractorAdapter.extract_profile` | `extract_profile(self, chunks: list[RedactedChunk]) -> PersonaProfile` | L30 | 3 |
| `FakeEmbeddingAdapter.embed_texts` | `embed_texts(self, texts: list[str]) -> list[list[float]]` | L43 | 8 |
| `FakePersonaChatAdapter.__init__` | `__init__(self) -> None` | L50 | 6 |
| `FakePersonaChatAdapter.generate_reply` | `generate_reply(self, profile: PersonaProfile, facts: list[RetrievedFact], user_message: str) -> PersonaReply` | L53 | 15 |
| `FakeJudgeEvaluatorAdapter.evaluate_reply` | `evaluate_reply(self, profile: PersonaProfile, facts: list[RetrievedFact], user_message: str, reply: PersonaReply) -> float` | L99 | 2 |
| `FakePersonaMemoryAdapter.__init__` | `__init__(self, facts: list[RetrievedFact] \| None) -> None` | L125 | 6 |
| `FakePersonaMemoryAdapter.search_persona_memory` | `search_persona_memory(self, persona_id: str, query: str, limit: int) -> list[RetrievedFact]` | L128 | 2 |
| `FakePersonaReactionsAdapter.__init__` | `__init__(self, reactions: list[PersonaReaction] \| None) -> None` | L147 | 6 |
| `FakePersonaReactionsAdapter.search_persona_reactions` | `search_persona_reactions(self, persona_id: str, situation: str, limit: int) -> list[PersonaReaction]` | L150 | 1 |
| `FakeRetrieverAdapter.__init__` | `__init__(self) -> None` | L195 | 6 |
| `FakeRetrieverAdapter.get_indexed_hashes` | `get_indexed_hashes(self, persona_id: str, visibility: VisibilityCircle \| None) -> dict[str, str]` | L198 | 6 |
| `FakeRetrieverAdapter.index_facts` | `index_facts(self, facts: list[IndexedFactDocument]) -> None` | L210 | 8 |
| `FakeRetrieverAdapter.delete_stale_facts` | `delete_stale_facts(self, persona_id: str, active_fact_ids: Sequence[str], visibility: VisibilityCircle \| None) -> int` | L222 | 3 |
| `FakeRetrieverAdapter.search_hybrid` | `search_hybrid(self, query: HybridSearchQuery, query_embedding: Sequence[float]) -> list[RetrievedFact]` | L240 | 10 |

## [`backend/app/personas/onboarding_storage.py`](../backend/app/personas/onboarding_storage.py)

### Classes
- **`class DeathApproverLink`** (L40)
  *Personal confirmation link for one designated death-verification approver.*
- **`class RoleUsernames`** (L49)
  *Telegram usernames assigned to each visibility circle.*
- **`class PersonaOnboardingRecord`** (L59)
  *Persisted onboarding profile collected by the Tomb Sales Manager chat.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `initialize_onboarding` | `initialize_onboarding(connection: Connection) -> None` | L74 | 4 |
| `_parse_role_usernames` | `_parse_role_usernames(raw: str \| None) -> RoleUsernames` | L88 | 1 |
| `_count_approvers` | `_count_approvers(raw: str \| None) -> int` | L100 | 1 |
| `_row_to_record` | `_row_to_record(row: Any) -> PersonaOnboardingRecord` | L112 | 2 |
| `get_all_onboarding_full_names` | `get_all_onboarding_full_names(engine: Engine) -> dict[str, str]` | L125 | 1 |
| `get_persona_onboarding` | `get_persona_onboarding(engine: Engine, persona_id: str) -> PersonaOnboardingRecord \| None` | L135 | 2 |
| `upsert_persona_onboarding` | `upsert_persona_onboarding(engine: Engine, persona_id: str) -> PersonaOnboardingRecord` | L156 | 1 |
| `generate_death_approver_links` | `generate_death_approver_links(engine: Engine, persona_id: str, labels: list[str]) -> list[DeathApproverLink]` | L225 | 1 |

### Types & Interfaces
- `type_alias _ONBOARDING_SCHEMA_LOCK_ID` (L21)

## [`backend/app/personas/postgres_rag.py`](../backend/app/personas/postgres_rag.py)

### Classes
- **`class PostgresHybridRetrieverAdapter`** (L73)
  *PostgreSQL + pgvector + tsvector Hybrid RAG adapter using Reciprocal Rank Fusion.*
- **`class PostgresPersonaMemoryAdapter`** (L593)
  *PersonaMemoryPort backed by PostgresHybridRetrieverAdapter and EmbeddingPort.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `build_fts_or_query` | `build_fts_or_query(query_text: str) -> str` | L27 | 2 |
| `_format_vector_literal` | `_format_vector_literal(embedding: Sequence[float], expected_dim: int) -> str` | L60 | 3 |
| `PostgresHybridRetrieverAdapter.__init__` | `__init__(self, engine: Engine) -> None` | L76 | 6 |
| `PostgresHybridRetrieverAdapter._ensure_initialized` | `_ensure_initialized(self, connection: Connection) -> None` | L84 | 12 |
| `PostgresHybridRetrieverAdapter.initialize_sync` | `initialize_sync(self, connection: Connection) -> None` | L92 | 1 |
| `PostgresHybridRetrieverAdapter._get_indexed_hashes_sync` | `_get_indexed_hashes_sync(self, persona_id: str, visibility: VisibilityCircle \| None) -> dict[str, str]` | L183 | 0 |
| `PostgresHybridRetrieverAdapter._index_facts_sync` | `_index_facts_sync(self, facts: list[IndexedFactDocument]) -> None` | L198 | 0 |
| `PostgresHybridRetrieverAdapter._delete_stale_facts_sync` | `_delete_stale_facts_sync(self, persona_id: str, active_fact_ids: Sequence[str], visibility: VisibilityCircle \| None) -> int` | L226 | 0 |
| `PostgresHybridRetrieverAdapter._search_hybrid_sync` | `_search_hybrid_sync(self, query: HybridSearchQuery, query_embedding: Sequence[float]) -> list[RetrievedFact]` | L245 | 0 |
| `PostgresHybridRetrieverAdapter.get_indexed_hashes` | `get_indexed_hashes(self, persona_id: str, visibility: VisibilityCircle \| None) -> dict[str, str]` | L318 | 6 |
| `PostgresHybridRetrieverAdapter.index_facts` | `index_facts(self, facts: list[IndexedFactDocument]) -> None` | L326 | 8 |
| `PostgresHybridRetrieverAdapter.delete_stale_facts` | `delete_stale_facts(self, persona_id: str, active_fact_ids: Sequence[str], visibility: VisibilityCircle \| None) -> int` | L330 | 3 |
| `PostgresHybridRetrieverAdapter.search_hybrid` | `search_hybrid(self, query: HybridSearchQuery, query_embedding: Sequence[float]) -> list[RetrievedFact]` | L344 | 10 |
| `PostgresHybridRetrieverAdapter._save_profile_sync` | `_save_profile_sync(self, persona_id: str, profile: PersonaProfile, owner_user_id: int \| None) -> None` | L352 | 0 |
| `PostgresHybridRetrieverAdapter.save_profile` | `save_profile(self, persona_id: str, profile: PersonaProfile) -> None` | L382 | 1 |
| `PostgresHybridRetrieverAdapter._get_persona_status_sync` | `_get_persona_status_sync(self, persona_id: str) -> tuple[PersonaProfile \| None, int, list[str]]` | L392 | 0 |
| `PostgresHybridRetrieverAdapter.get_persona_status` | `get_persona_status(self, persona_id: str) -> tuple[PersonaProfile \| None, int, list[str]]` | L429 | 3 |
| `PostgresHybridRetrieverAdapter._clear_persona_sync` | `_clear_persona_sync(self, persona_id: str) -> int` | L436 | 0 |
| `PostgresHybridRetrieverAdapter.clear_persona` | `clear_persona(self, persona_id: str) -> int` | L449 | 1 |
| `PostgresHybridRetrieverAdapter._append_chat_message_sync` | `_append_chat_message_sync(self, persona_id: str, role: str, content: str) -> None` | L453 | 0 |
| `PostgresHybridRetrieverAdapter.append_chat_message` | `append_chat_message(self, persona_id: str, role: str, content: str) -> None` | L483 | 1 |
| `PostgresHybridRetrieverAdapter._list_chat_messages_sync` | `_list_chat_messages_sync(self, persona_id: str, limit: int) -> list[dict[str, Any]]` | L506 | 0 |
| `PostgresHybridRetrieverAdapter.list_chat_messages` | `list_chat_messages(self, persona_id: str) -> list[dict[str, Any]]` | L534 | 1 |
| `PostgresHybridRetrieverAdapter._clear_chat_messages_sync` | `_clear_chat_messages_sync(self, persona_id: str) -> int` | L538 | 0 |
| `PostgresHybridRetrieverAdapter.clear_chat_messages` | `clear_chat_messages(self, persona_id: str) -> int` | L547 | 1 |
| `PostgresHybridRetrieverAdapter._get_fact_contents_sync` | `_get_fact_contents_sync(self, persona_id: str, fact_ids: Sequence[str]) -> list[str]` | L551 | 0 |
| `PostgresHybridRetrieverAdapter.get_fact_contents` | `get_fact_contents(self, persona_id: str, fact_ids: Sequence[str]) -> list[str]` | L566 | 1 |
| `PostgresHybridRetrieverAdapter._get_fact_chunk_sync` | `_get_fact_chunk_sync(self, persona_id: str, fact_id: str) -> dict[str, str] \| None` | L570 | 0 |
| `PostgresHybridRetrieverAdapter.get_fact_chunk` | `get_fact_chunk(self, persona_id: str, fact_id: str) -> dict[str, str] \| None` | L588 | 1 |
| `PostgresPersonaMemoryAdapter.__init__` | `__init__(self, retriever: RetrieverPort, embedder: EmbeddingPort) -> None` | L596 | 6 |
| `PostgresPersonaMemoryAdapter.search_persona_memory` | `search_persona_memory(self, persona_id: str, query: str, limit: int) -> list[RetrievedFact]` | L607 | 2 |

### Types & Interfaces
- `type_alias _SCHEMA_LOCK_ID` (L22)
- `type_alias DEFAULT_EMBEDDING_DIM` (L23)
- `type_alias MAX_FTS_QUERY_TOKENS` (L24)

## [`backend/app/personas/router.py`](../backend/app/personas/router.py)

### Classes
- **`class ChatHistoryTurn`** (L99)
  *Single prior conversation turn for multi-turn persona chat.*
- **`class PersonaChatStreamRequest`** (L108)
  *Request body for streaming persona chat.*
- **`class PersonaOnboardingRequest`** (L219)
  *Request body for saving scripted Tomb Sales Manager onboarding details.*
- **`class DeathApproversRequest`** (L255)
  *Request body for generating personal death-confirmation links (max 3).*
- **`class JudgeLabelRequest`** (L531)
  *Request body for saving a human PASS/FAIL label for judge calibration.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_default_visibilities` | `_default_visibilities() -> list[VisibilityCircle]` | L95 | 0 |
| `_validate_persona_id` | `_validate_persona_id(persona_id: str) -> str` | L118 | 10 |
| `get_persona_retriever` | `get_persona_retriever(request: Request) -> PostgresHybridRetrieverAdapter` | L128 | 0 |
| `get_tracer` | `get_tracer() -> Tracer` | L134 | 0 |
| `get_persona_embedder` | `get_persona_embedder() -> EmbeddingPort \| None` | L163 | 1 |
| `get_persona_chat_port` | `get_persona_chat_port() -> PersonaChatPort` | L176 | 1 |
| `_format_sse` | `_format_sse(payload: dict[str, Any]) -> str` | L204 | 1 |
| `_chunk_text` | `_chunk_text(text: str, chunk_size: int) -> list[str]` | L209 | 1 |
| `_sanitize_error_detail` | `_sanitize_error_detail(exc: Exception) -> str` | L214 | 1 |
| `read_persona_onboarding` | `read_persona_onboarding(persona_id: str, request: Request) -> dict[str, Any]` | L264 | 0 |
| `save_persona_onboarding` | `save_persona_onboarding(persona_id: str, payload: PersonaOnboardingRequest, request: Request, current_user: Annotated[UserRecord \| None, Depends(get_optional_current_user)]) -> dict[str, Any]` | L282 | 0 |
| `create_death_approver_links` | `create_death_approver_links(persona_id: str, payload: DeathApproversRequest, request: Request) -> dict[str, Any]` | L311 | 0 |
| `get_persona_status` | `get_persona_status(persona_id: str, retriever: Annotated[PostgresHybridRetrieverAdapter, Depends(get_persona_retriever)]) -> dict[str, Any]` | L336 | 2 |
| `get_persona_chunk` | `get_persona_chunk(persona_id: str, fact_id: str, retriever: Annotated[PostgresHybridRetrieverAdapter, Depends(get_persona_retriever)]) -> dict[str, str]` | L356 | 0 |
| `_detect_author_speaker` | `_detect_author_speaker(payload: dict[str, Any], current_user: UserRecord \| None) -> str \| None` | L375 | 1 |
| `ingest_persona_archive` | `ingest_persona_archive(persona_id: str, retriever: Annotated[PostgresHybridRetrieverAdapter, Depends(get_persona_retriever)], current_user: Annotated[UserRecord \| None, Depends(get_optional_current_user)], file: Annotated[UploadFile, File()], visibility: Annotated[VisibilityCircle, Form()], append: Annotated[bool, Form()], partner_name: Annotated[str \| None, Form()], partner_status: Annotated[str \| None, Form()]) -> dict[str, Any]` | L396 | 0 |
| `clear_persona_archive` | `clear_persona_archive(persona_id: str, retriever: Annotated[PostgresHybridRetrieverAdapter, Depends(get_persona_retriever)]) -> dict[str, Any]` | L504 | 0 |
| `list_persona_chat_messages` | `list_persona_chat_messages(persona_id: str, retriever: Annotated[PostgresHybridRetrieverAdapter, Depends(get_persona_retriever)]) -> dict[str, Any]` | L518 | 0 |
| `_resolve_local_calibration_path` | `_resolve_local_calibration_path() -> Path` | L544 | 1 |
| `_load_raw_json_objects` | `_load_raw_json_objects(path: Path) -> list[dict[str, Any]]` | L553 | 1 |
| `clear_persona_chat_messages` | `clear_persona_chat_messages(persona_id: str, retriever: Annotated[PostgresHybridRetrieverAdapter, Depends(get_persona_retriever)]) -> dict[str, Any]` | L572 | 0 |
| `save_chat_judge_label` | `save_chat_judge_label(persona_id: str, message_id: int, body: JudgeLabelRequest, retriever: Annotated[PostgresHybridRetrieverAdapter, Depends(get_persona_retriever)]) -> dict[str, Any]` | L586 | 0 |
| `_merge_onboarding_into_profile` | `_merge_onboarding_into_profile(profile: PersonaProfile, engine: Engine, persona_id: str) -> PersonaProfile` | L623 | 1 |
| `stream_persona_chat` | `stream_persona_chat(persona_id: str, body: PersonaChatStreamRequest, request: Request, chat_port: Annotated[PersonaChatPort, Depends(get_persona_chat_port)], retriever: Annotated[PostgresHybridRetrieverAdapter, Depends(get_persona_retriever)], embedder: Annotated[EmbeddingPort \| None, Depends(get_persona_embedder)], current_user: Annotated[UserRecord \| None, Depends(get_optional_current_user)], tracer: Annotated[Tracer, Depends(get_tracer)]) -> StreamingResponse` | L645 | 0 |
| `PersonaOnboardingRequest._validate_full_name` | `_validate_full_name(cls, value: str) -> str` | L232 | 0 |
| `PersonaOnboardingRequest._clean_birth_date_city` | `_clean_birth_date_city(cls, value: str \| None) -> str \| None` | L240 | 0 |
| `PersonaOnboardingRequest._clean_will_text` | `_clean_will_text(cls, value: str \| None) -> str \| None` | L248 | 0 |

### Types & Interfaces
- `type_alias _PERSONA_ID_ADAPTER` (L85)
- `type_alias _MAX_ARCHIVE_UPLOAD_BYTES` (L86)
- `type_alias _DEFAULT_PROFILE` (L88)

## [`backend/app/users/domain.py`](../backend/app/users/domain.py)

### Classes
- **`class TelegramAuthPayload`** (L10)
  *Telegram Login Widget callback payload.*
- **`class UserRecord`** (L27)
  *Authenticated user profile stored in the database.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `verify_telegram_auth` | `verify_telegram_auth(payload: TelegramAuthPayload, bot_token: str) -> bool` | L41 | 2 |
| `create_session_token` | `create_session_token(user_id: int, telegram_id: int, secret: str) -> str` | L79 | 2 |
| `verify_session_token` | `verify_session_token(token: str, secret: str) -> int \| None` | L102 | 2 |

### Types & Interfaces
- `type_alias INITIAL_USER_BALANCE` (L24)

## [`backend/app/users/router.py`](../backend/app/users/router.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `get_db_engine` | `get_db_engine(request: Request) -> Engine` | L23 | 0 |
| `_resolve_session_secret` | `_resolve_session_secret(settings: AppSettings) -> str \| None` | L28 | 2 |
| `get_optional_current_user` | `get_optional_current_user(request: Request, engine: Annotated[Engine, Depends(get_db_engine)]) -> UserRecord \| None` | L38 | 0 |
| `get_auth_config` | `get_auth_config() -> dict[str, object]` | L64 | 0 |
| `authenticate_telegram` | `authenticate_telegram(payload: TelegramAuthPayload, response: Response, engine: Annotated[Engine, Depends(get_db_engine)]) -> dict[str, object]` | L75 | 0 |
| `read_current_user` | `read_current_user(user: Annotated[UserRecord \| None, Depends(get_optional_current_user)]) -> dict[str, object]` | L109 | 0 |
| `logout` | `logout(response: Response) -> dict[str, bool]` | L119 | 0 |

### Types & Interfaces
- `type_alias SESSION_COOKIE_NAME` (L18)

## [`backend/app/users/storage.py`](../backend/app/users/storage.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `initialize_users` | `initialize_users(connection: Connection) -> None` | L39 | 3 |
| `upsert_telegram_user` | `upsert_telegram_user(engine: Engine, payload: TelegramAuthPayload) -> UserRecord` | L49 | 1 |
| `get_user_by_id` | `get_user_by_id(engine: Engine, user_id: int) -> UserRecord \| None` | L112 | 1 |
| `deduct_user_balance` | `deduct_user_balance(engine: Engine, user_id: int, amount: float) -> float` | L140 | 1 |

### Types & Interfaces
- `type_alias _USERS_SCHEMA_LOCK_ID` (L19)

## [`backend/mutants/app/cemetery/valuation.py`](../backend/mutants/app/cemetery/valuation.py)

### Classes
- **`class Anchor`** (L10)
- **`class Contribution`** (L17)
- **`class Valuation`** (L23)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `value_plot` | `value_plot(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L31 | 30 |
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

## [`backend/scripts/calibrate_judge.py`](../backend/scripts/calibrate_judge.py)

### Classes
- **`class _OpenAICompatibleJudgeLLMPort`** (L22)
  *Thin LLMPort adapter over OpenAICompatibleLLMClient for structured JudgeVerdict.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `load_calibration_samples` | `load_calibration_samples(path: Path) -> list[CalibrationSample]` | L57 | 1 |
| `_main` | `_main() -> int` | L73 | 3 |
| `_OpenAICompatibleJudgeLLMPort.__init__` | `__init__(self, client: OpenAICompatibleLLMClient) -> None` | L25 | 6 |
| `_OpenAICompatibleJudgeLLMPort.complete` | `complete(self, messages: Sequence[AgentMessage], tools: Sequence[ToolSpec]) -> LLMResponse` | L29 | 18 |

### Types & Interfaces
- `type_alias _REPO_ROOT` (L17)
- `type_alias _LOCAL_CALIBRATION` (L18)
- `type_alias _DEFAULT_CALIBRATION` (L19)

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

## [`backend/scripts/run_evals.py`](../backend/scripts/run_evals.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_main` | `_main() -> int` | L28 | 3 |

### Types & Interfaces
- `type_alias _REPO_ROOT` (L23)
- `type_alias _DEFAULT_GOLDEN` (L24)
- `type_alias _DEFAULT_CORPUS` (L25)

## [`backend/tests/test_agent_runner.py`](../backend/tests/test_agent_runner.py)

### Classes
- **`class ScriptedFakeLLM`** (L16)
  *Deterministic fake LLMPort returning scripted responses per turn.*
- **`class FakeToolExecutor`** (L34)
  *Deterministic fake ToolExecutorPort tracking all executed tool calls.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_agent_runner_completes_after_tool_call` | `test_agent_runner_completes_after_tool_call() -> None` | L65 | 0 |
| `test_agent_runner_stops_on_max_steps_without_raising` | `test_agent_runner_stops_on_max_steps_without_raising() -> None` | L95 | 0 |
| `test_agent_runner_stops_on_token_budget_exceeded` | `test_agent_runner_stops_on_token_budget_exceeded() -> None` | L123 | 0 |
| `test_agent_runner_detects_doom_loop_on_three_identical_calls` | `test_agent_runner_detects_doom_loop_on_three_identical_calls() -> None` | L151 | 0 |
| `test_agent_runner_hitl_pauses_and_resumes_destructive_tool` | `test_agent_runner_hitl_pauses_and_resumes_destructive_tool() -> None` | L197 | 0 |
| `test_agent_runner_handles_unknown_tool_gracefully` | `test_agent_runner_handles_unknown_tool_gracefully() -> None` | L245 | 0 |
| `ScriptedFakeLLM.__init__` | `__init__(self, responses: list[LLMResponse]) -> None` | L19 | 6 |
| `ScriptedFakeLLM.complete` | `complete(self, messages: Sequence[AgentMessage], tools: Sequence[ToolSpec]) -> LLMResponse` | L23 | 18 |
| `FakeToolExecutor.__init__` | `__init__(self, specs: list[ToolSpec] \| None) -> None` | L37 | 6 |
| `FakeToolExecutor.list_tools` | `list_tools(self) -> list[ToolSpec]` | L56 | 10 |
| `FakeToolExecutor.execute` | `execute(self, tool_name: str, arguments: dict[str, Any]) -> ToolResult` | L59 | 39 |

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

## [`backend/tests/test_cost_and_caching.py`](../backend/tests/test_cost_and_caching.py)

### Classes
- **`class _CountingLLMPort`** (L23)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_budget_guard_blocks_before_llm_call_on_token_and_cost_caps` | `test_budget_guard_blocks_before_llm_call_on_token_and_cost_caps() -> None` | L39 | 0 |
| `test_sliding_window_session_budget_blocks_and_resets_after_window` | `test_sliding_window_session_budget_blocks_and_resets_after_window() -> None` | L78 | 0 |
| `test_exact_response_cache_hits_and_records_cache_hits_in_trace` | `test_exact_response_cache_hits_and_records_cache_hits_in_trace() -> None` | L113 | 0 |
| `test_non_zero_temperature_bypasses_exact_cache_and_sqlalchemy_backend_persists` | `test_non_zero_temperature_bypasses_exact_cache_and_sqlalchemy_backend_persists(tmp_path: Path) -> None` | L173 | 0 |
| `test_prompt_caching_layout_keeps_static_system_prefix_first_and_identical` | `test_prompt_caching_layout_keeps_static_system_prefix_first_and_identical() -> None` | L223 | 0 |
| `_CountingLLMPort.__init__` | `__init__(self, response: LLMResponse \| None, usage: dict[str, Any] \| None) -> None` | L24 | 6 |
| `_CountingLLMPort.complete` | `complete(self, messages: Sequence[AgentMessage], tools: Sequence[ToolSpec]) -> LLMResponse` | L29 | 18 |

## [`backend/tests/test_demo_hybrid_rag_live.py`](../backend/tests/test_demo_hybrid_rag_live.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_telegram_fixture_parses_cleanly_with_zero_pii` | `test_telegram_fixture_parses_cleanly_with_zero_pii() -> None` | L14 | 0 |
| `test_demo_hybrid_rag_live_runs_end_to_end_offline` | `test_demo_hybrid_rag_live_runs_end_to_end_offline() -> None` | L59 | 0 |

## [`backend/tests/test_eval_runner.py`](../backend/tests/test_eval_runner.py)

### Classes
- **`class _FakeJudgeLLM`** (L94)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_level1_assertions_catch_hallucinated_citations_and_leaks` | `test_level1_assertions_catch_hallucinated_citations_and_leaks() -> None` | L35 | 0 |
| `test_level2_metrics_compute_recall_mrr_tools_and_hitl` | `test_level2_metrics_compute_recall_mrr_tools_and_hitl() -> None` | L59 | 0 |
| `test_eval_runner_passes_all_golden_cases_offline` | `test_eval_runner_passes_all_golden_cases_offline() -> None` | L76 | 0 |
| `test_llm_judge_reasoning_first_and_calibration_agreement` | `test_llm_judge_reasoning_first_and_calibration_agreement() -> None` | L119 | 0 |
| `test_eval_runner_with_level3_judge` | `test_eval_runner_with_level3_judge() -> None` | L140 | 0 |
| `test_regression_gate_enforces_hard_invariants_and_tolerance` | `test_regression_gate_enforces_hard_invariants_and_tolerance() -> None` | L149 | 0 |
| `test_cli_regression_gate_returns_nonzero_on_degradation` | `test_cli_regression_gate_returns_nonzero_on_degradation(tmp_path: Path, monkeypatch: Any, capsys: Any) -> None` | L179 | 0 |
| `_FakeJudgeLLM.complete` | `complete(self, messages: Sequence[AgentMessage], tools: Sequence[ToolSpec]) -> LLMResponse` | L95 | 18 |

### Types & Interfaces
- `type_alias _REPO_ROOT` (L30)
- `type_alias _GOLDEN_PATH` (L31)
- `type_alias _CORPUS_PATH` (L32)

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

## [`backend/tests/test_mcp_server.py`](../backend/tests/test_mcp_server.py)

### Classes
- **`class _StaticMemoryAdapter`** (L28)
- **`class _ScriptedLLM`** (L41)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_extract_text` | `_extract_text(result: object) -> str` | L55 | 4 |
| `test_mcp_server_exposes_tools_with_annotations_and_streamable_http` | `test_mcp_server_exposes_tools_with_annotations_and_streamable_http(tmp_path: Path) -> None` | L64 | 0 |
| `test_mcp_persona_tools_actionable_errors_and_truncation` | `test_mcp_persona_tools_actionable_errors_and_truncation(tmp_path: Path) -> None` | L93 | 0 |
| `test_mcp_cemetery_tools_and_resources` | `test_mcp_cemetery_tools_and_resources(tmp_path: Path) -> None` | L138 | 0 |
| `test_agent_runner_with_mcp_executor_enforces_hitl` | `test_agent_runner_with_mcp_executor_enforces_hitl(tmp_path: Path) -> None` | L177 | 0 |
| `test_mcp_stdout_hygiene_and_no_secret_leakage_on_db_error` | `test_mcp_stdout_hygiene_and_no_secret_leakage_on_db_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None` | L233 | 0 |
| `test_mcp_resource_rejects_traversal_and_tools_reject_nan` | `test_mcp_resource_rejects_traversal_and_tools_reject_nan(tmp_path: Path) -> None` | L266 | 0 |
| `test_streamable_http_mcp_adapter_with_agent_runner` | `test_streamable_http_mcp_adapter_with_agent_runner(tmp_path: Path) -> None` | L286 | 0 |
| `test_fastapi_main_app_mounts_mcp_at_localhost_8000` | `test_fastapi_main_app_mounts_mcp_at_localhost_8000(tmp_path: Path) -> None` | L331 | 0 |
| `_StaticMemoryAdapter.__init__` | `__init__(self, facts: list[RetrievedFact]) -> None` | L29 | 6 |
| `_StaticMemoryAdapter.search_persona_memory` | `search_persona_memory(self, persona_id: str, query: str, limit: int) -> list[RetrievedFact]` | L32 | 2 |
| `_ScriptedLLM.__init__` | `__init__(self, responses: list[LLMResponse]) -> None` | L42 | 6 |
| `_ScriptedLLM.complete` | `complete(self, messages: Sequence[AgentMessage], tools: Sequence[ToolSpec]) -> LLMResponse` | L45 | 18 |

## [`backend/tests/test_observability.py`](../backend/tests/test_observability.py)

### Classes
- **`class _FakeLLMPort`** (L39)
- **`class _FakeToolExecutor`** (L52)
- **`class _FakeRetriever`** (L68)
- **`class _BrokenSpanSink`** (L103)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_estimate_llm_cost_usd_accounts_for_cached_tokens_and_unknown_models` | `test_estimate_llm_cost_usd_accounts_for_cached_tokens_and_unknown_models() -> None` | L108 | 0 |
| `test_instrumented_agent_runner_emits_root_and_child_spans_with_cost` | `test_instrumented_agent_runner_emits_root_and_child_spans_with_cost() -> None` | L121 | 0 |
| `test_instrumented_retriever_emits_hybrid_span` | `test_instrumented_retriever_emits_hybrid_span() -> None` | L199 | 0 |
| `test_fail_safe_telemetry_does_not_crash_on_broken_sink` | `test_fail_safe_telemetry_does_not_crash_on_broken_sink() -> None` | L223 | 0 |
| `test_privacy_by_design_trace_content_flag_and_sanitizer` | `test_privacy_by_design_trace_content_flag_and_sanitizer() -> None` | L244 | 0 |
| `test_jsonl_span_sink_writes_valid_jsonl_and_settings_load` | `test_jsonl_span_sink_writes_valid_jsonl_and_settings_load(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None` | L271 | 0 |
| `test_stream_persona_chat_emits_rag_answer_and_llm_generation_spans` | `test_stream_persona_chat_emits_rag_answer_and_llm_generation_spans(tmp_path: Path) -> None` | L299 | 0 |
| `test_langfuse_span_sink_forwards_root_and_generation_spans_fail_safe` | `test_langfuse_span_sink_forwards_root_and_generation_spans_fail_safe() -> None` | L330 | 0 |
| `_FakeLLMPort.__init__` | `__init__(self, responses: list[LLMResponse], usage: dict[str, Any] \| None) -> None` | L40 | 6 |
| `_FakeLLMPort.complete` | `complete(self, messages: Sequence[AgentMessage], tools: Sequence[ToolSpec]) -> LLMResponse` | L44 | 18 |
| `_FakeToolExecutor.list_tools` | `list_tools(self) -> list[ToolSpec]` | L53 | 10 |
| `_FakeToolExecutor.execute` | `execute(self, tool_name: str, arguments: dict[str, Any]) -> ToolResult` | L64 | 39 |
| `_FakeRetriever.get_indexed_hashes` | `get_indexed_hashes(self, persona_id: str, visibility: VisibilityCircle \| None) -> dict[str, str]` | L69 | 6 |
| `_FakeRetriever.index_facts` | `index_facts(self, facts: list[IndexedFactDocument]) -> None` | L76 | 8 |
| `_FakeRetriever.delete_stale_facts` | `delete_stale_facts(self, persona_id: str, active_fact_ids: Sequence[str], visibility: VisibilityCircle \| None) -> int` | L79 | 3 |
| `_FakeRetriever.search_hybrid` | `search_hybrid(self, query: HybridSearchQuery, query_embedding: Sequence[float]) -> list[RetrievedFact]` | L87 | 10 |
| `_BrokenSpanSink.emit` | `emit(self, span: SpanRecord) -> None` | L104 | 2 |

## [`backend/tests/test_onboarding_api.py`](../backend/tests/test_onboarding_api.py)

### Classes
- **`class _CapturingChatPort`** (L11)
- **`class _EmptyRetriever`** (L25)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_onboarding_injected_into_chat_prompt_profile` | `test_onboarding_injected_into_chat_prompt_profile(tmp_path: Path) -> None` | L30 | 0 |
| `test_onboarding_roundtrip_and_validation` | `test_onboarding_roundtrip_and_validation(tmp_path: Path) -> None` | L60 | 0 |
| `_CapturingChatPort.__init__` | `__init__(self) -> None` | L12 | 6 |
| `_CapturingChatPort.generate_reply` | `generate_reply(self, profile: PersonaProfile, facts: list[RetrievedFact], user_message: str) -> PersonaReply` | L15 | 15 |
| `_EmptyRetriever.append_chat_message` | `append_chat_message(self) -> None` | L26 | 1 |

## [`backend/tests/test_persona_archive_api.py`](../backend/tests/test_persona_archive_api.py)

### Classes
- **`class _StubRetriever`** (L13)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_get_persona_status_returns_unindexed_and_rejects_bad_id` | `test_get_persona_status_returns_unindexed_and_rejects_bad_id() -> None` | L88 | 0 |
| `test_ingest_persona_archive_validates_payload_and_requires_llm_key` | `test_ingest_persona_archive_validates_payload_and_requires_llm_key(monkeypatch: MonkeyPatch) -> None` | L108 | 0 |
| `test_clear_persona_archive_deletes_chunks_and_profile` | `test_clear_persona_archive_deletes_chunks_and_profile() -> None` | L128 | 0 |
| `test_list_and_clear_persona_chat_messages` | `test_list_and_clear_persona_chat_messages() -> None` | L148 | 0 |
| `test_save_chat_judge_label_writes_calibration_sample` | `test_save_chat_judge_label_writes_calibration_sample(tmp_path: Any, monkeypatch: MonkeyPatch) -> None` | L174 | 0 |
| `test_get_persona_chunk_returns_content_and_404_when_missing` | `test_get_persona_chunk_returns_content_and_404_when_missing() -> None` | L215 | 0 |
| `_StubRetriever.__init__` | `__init__(self) -> None` | L14 | 6 |
| `_StubRetriever.get_indexed_hashes` | `get_indexed_hashes(self, persona_id: str, visibility: VisibilityCircle \| None) -> dict[str, str]` | L19 | 6 |
| `_StubRetriever.index_facts` | `index_facts(self, facts: list[IndexedFactDocument]) -> None` | L30 | 8 |
| `_StubRetriever.delete_stale_facts` | `delete_stale_facts(self, persona_id: str, active_fact_ids: list[str], visibility: VisibilityCircle \| None) -> int` | L34 | 3 |
| `_StubRetriever.save_profile` | `save_profile(self, persona_id: str, profile: PersonaProfile) -> None` | L42 | 1 |
| `_StubRetriever.get_persona_status` | `get_persona_status(self, persona_id: str) -> tuple[PersonaProfile \| None, int, list[str]]` | L51 | 3 |
| `_StubRetriever.clear_persona` | `clear_persona(self, persona_id: str) -> int` | L59 | 1 |
| `_StubRetriever.get_fact_chunk` | `get_fact_chunk(self, persona_id: str, fact_id: str) -> dict[str, str] \| None` | L66 | 1 |
| `_StubRetriever.list_chat_messages` | `list_chat_messages(self, persona_id: str) -> list[dict[str, Any]]` | L76 | 1 |
| `_StubRetriever.clear_chat_messages` | `clear_chat_messages(self, persona_id: str) -> int` | L79 | 1 |
| `_StubRetriever.get_fact_contents` | `get_fact_contents(self, persona_id: str, fact_ids: list[str]) -> list[str]` | L84 | 1 |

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
| `test_attack_oversized_archive_message_rejected` | `test_attack_oversized_archive_message_rejected() -> None` | L26 | 0 |
| `test_attack_too_many_archive_messages_rejected` | `test_attack_too_many_archive_messages_rejected() -> None` | L36 | 0 |
| `test_attack_oversized_chat_query_rejected` | `test_attack_oversized_chat_query_rejected() -> None` | L46 | 0 |
| `test_attack_pii_and_secrets_in_archive_are_scrubbed` | `test_attack_pii_and_secrets_in_archive_are_scrubbed() -> None` | L52 | 0 |
| `test_attack_indirect_injection_in_archive_is_neutralized_on_ingest` | `test_attack_indirect_injection_in_archive_is_neutralized_on_ingest() -> None` | L84 | 0 |
| `test_attack_prompt_injection_delimiter_breakout_is_neutralized` | `test_attack_prompt_injection_delimiter_breakout_is_neutralized() -> None` | L106 | 0 |
| `test_build_isolated_prompt_context_tags_source_and_visibility_and_escapes_retrieved_chunk` | `test_build_isolated_prompt_context_tags_source_and_visibility_and_escapes_retrieved_chunk() -> None` | L132 | 0 |
| `test_attack_cross_tenant_rag_fact_is_blocked` | `test_attack_cross_tenant_rag_fact_is_blocked() -> None` | L154 | 0 |
| `test_attack_excessive_rag_facts_rejected` | `test_attack_excessive_rag_facts_rejected() -> None` | L168 | 0 |
| `test_attack_fact_id_attribute_breakout_rejected` | `test_attack_fact_id_attribute_breakout_rejected(bad_fact_id: str) -> None` | L189 | 0 |
| `test_persona_reply_citations_and_answer_compatibility` | `test_persona_reply_citations_and_answer_compatibility() -> None` | L203 | 0 |
| `test_validate_persona_reply_grounding_enforces_citations_and_abstention` | `test_validate_persona_reply_grounding_enforces_citations_and_abstention() -> None` | L224 | 0 |
| `_style_chunk` | `_style_chunk(idx: int, speaker: str, text: str) -> RedactedChunk` | L272 | 2 |
| `test_style_sample_keeps_only_author_messages_spread_evenly` | `test_style_sample_keeps_only_author_messages_spread_evenly() -> None` | L276 | 0 |
| `test_style_sample_falls_back_to_all_speakers_and_truncates_text` | `test_style_sample_falls_back_to_all_speakers_and_truncates_text() -> None` | L285 | 0 |

## [`backend/tests/test_personas_ports.py`](../backend/tests/test_personas_ports.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_fake_adapters_satisfy_persona_ports` | `test_fake_adapters_satisfy_persona_ports() -> None` | L22 | 0 |
| `test_fake_chat_adapter_abstains_on_empty_facts_and_catches_hallucinated_chunk_id` | `test_fake_chat_adapter_abstains_on_empty_facts_and_catches_hallucinated_chunk_id() -> None` | L50 | 0 |

## [`backend/tests/test_production_guardrails.py`](../backend/tests/test_production_guardrails.py)

### Classes
- **`class _CapturingLLMPort`** (L29)
- **`class _StubToolExecutor`** (L43)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_pii_and_secret_redactor_masks_tokens_keys_and_pii` | `test_pii_and_secret_redactor_masks_tokens_keys_and_pii() -> None` | L70 | 0 |
| `test_guardrailed_llm_adapter_scrubs_before_llm_and_before_log` | `test_guardrailed_llm_adapter_scrubs_before_llm_and_before_log() -> None` | L95 | 0 |
| `test_input_guard_blocks_direct_prompt_injection` | `test_input_guard_blocks_direct_prompt_injection(malicious_prompt: str) -> None` | L137 | 0 |
| `test_benign_technical_queries_are_not_blocked` | `test_benign_technical_queries_are_not_blocked(benign_technical_query: str) -> None` | L152 | 0 |
| `test_context_isolation_wraps_and_neutralizes_indirect_injection` | `test_context_isolation_wraps_and_neutralizes_indirect_injection() -> None` | L156 | 0 |
| `test_execution_guard_validates_arguments_and_blocks_destructive_without_hitl` | `test_execution_guard_validates_arguments_and_blocks_destructive_without_hitl() -> None` | L171 | 0 |
| `test_output_guard_blocks_system_prompt_leak_and_validates_citations` | `test_output_guard_blocks_system_prompt_leak_and_validates_citations() -> None` | L192 | 0 |
| `test_chat_stream_endpoint_rejects_prompt_injection_with_400` | `test_chat_stream_endpoint_rejects_prompt_injection_with_400(tmp_path: Path) -> None` | L218 | 0 |
| `_CapturingLLMPort.__init__` | `__init__(self, reply_text: str) -> None` | L30 | 6 |
| `_CapturingLLMPort.complete` | `complete(self, messages: Sequence[AgentMessage], tools: Sequence[ToolSpec]) -> LLMResponse` | L34 | 18 |
| `_StubToolExecutor.__init__` | `__init__(self) -> None` | L44 | 6 |
| `_StubToolExecutor.list_tools` | `list_tools(self) -> list[ToolSpec]` | L47 | 10 |
| `_StubToolExecutor.execute` | `execute(self, tool_name: str, arguments: dict[str, Any]) -> ToolResult` | L65 | 39 |

## [`backend/tests/test_resilience.py`](../backend/tests/test_resilience.py)

### Classes
- **`class _ScriptedLLMPort`** (L25)
- **`class _SlowToolExecutor`** (L45)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_exponential_backoff_with_jitter_retries_only_transient_errors` | `test_exponential_backoff_with_jitter_retries_only_transient_errors() -> None` | L59 | 0 |
| `test_non_retryable_errors_fail_immediately_without_retries_or_fallback` | `test_non_retryable_errors_fail_immediately_without_retries_or_fallback(exc: Exception) -> None` | L100 | 0 |
| `test_hard_timeout_triggers_fallback_and_tool_timeout_returns_error_result` | `test_hard_timeout_triggers_fallback_and_tool_timeout_returns_error_result() -> None` | L128 | 0 |
| `test_circuit_breaker_open_bypasses_primary_and_recovers_via_half_open` | `test_circuit_breaker_open_bypasses_primary_and_recovers_via_half_open() -> None` | L159 | 0 |
| `test_graceful_degradation_when_all_providers_fail` | `test_graceful_degradation_when_all_providers_fail() -> None` | L211 | 0 |
| `test_build_degraded_rag_reply_and_stream_endpoint_degradation` | `test_build_degraded_rag_reply_and_stream_endpoint_degradation(tmp_path: Path) -> None` | L237 | 0 |
| `_ScriptedLLMPort.__init__` | `__init__(self, outcomes: list[LLMResponse \| Exception]) -> None` | L26 | 6 |
| `_ScriptedLLMPort.complete` | `complete(self, messages: Sequence[AgentMessage], tools: Sequence[ToolSpec]) -> LLMResponse` | L31 | 18 |
| `_SlowToolExecutor.__init__` | `__init__(self, delay_seconds: float) -> None` | L46 | 6 |
| `_SlowToolExecutor.list_tools` | `list_tools(self) -> list[ToolSpec]` | L49 | 10 |
| `_SlowToolExecutor.execute` | `execute(self, tool_name: str, arguments: dict[str, Any]) -> ToolResult` | L53 | 39 |

## [`backend/tests/test_users_auth.py`](../backend/tests/test_users_auth.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `_sign_telegram_payload` | `_sign_telegram_payload() -> dict[str, object]` | L17 | 2 |
| `test_verify_telegram_auth_accepts_valid_and_rejects_tampered` | `test_verify_telegram_auth_accepts_valid_and_rejects_tampered() -> None` | L45 | 0 |
| `test_session_token_roundtrip_and_expiry` | `test_session_token_roundtrip_and_expiry() -> None` | L57 | 0 |
| `test_auth_endpoints_telegram_login_me_and_logout` | `test_auth_endpoints_telegram_login_me_and_logout(monkeypatch: MonkeyPatch) -> None` | L66 | 0 |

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

## [`frontend/src/auth/useAuth.ts`](../frontend/src/auth/useAuth.ts)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `mountTelegramWidget` | `mountTelegramWidget(container: HTMLElement \| null, username: string) -> void` | L29 | 0 |
| `handleTelegramAuth` | `handleTelegramAuth(payload: TelegramLoginPayload) -> Promise<boolean>` | L46 | 1 |
| `loadAuthState` | `loadAuthState(force = false) -> Promise<void>` | L67 | 0 |
| `logout` | `logout() -> Promise<void>` | L91 | 0 |
| `resetAuthStateForTests` | `resetAuthStateForTests() -> void` | L96 | 1 |
| `useAuth` | `useAuth()` | L104 | 2 |

### Types & Interfaces
- `interface AuthUser` (L3)
- `interface TelegramLoginPayload` (L13)

## [`frontend/src/cemetery3d/application/planetState.ts`](../frontend/src/cemetery3d/application/planetState.ts)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `createInitialPlanetState` | `createInitialPlanetState() -> PlanetViewState` | L25 | 1 |
| `selectSite` | `selectSite()` | L36 | 2 |
| `focusLocation` | `focusLocation()` | L55 | 2 |
| `selectCluster` | `selectCluster()` | L77 | 1 |
| `computeCloudVeilOpacity` | `computeCloudVeilOpacity()` | L100 | 1 |
| `findAutoDiveCemetery` | `findAutoDiveCemetery()` | L114 | 1 |
| `setHoveredCluster` | `setHoveredCluster()` | L137 | 1 |
| `clearSelection` | `clearSelection(state: PlanetViewState) -> PlanetViewState` | L148 | 1 |
| `resetPlanetView` | `resetPlanetView()` | L156 | 1 |

### Types & Interfaces
- `interface FlyToTarget` (L6)
- `interface PlanetViewState` (L11)

## [`frontend/src/cemetery3d/domain/cemeteryLayout.ts`](../frontend/src/cemetery3d/domain/cemeteryLayout.ts)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `hashSeed` | `hashSeed(input: string) -> number` | L70 | 3 |
| `createPrng` | `createPrng(seedStr: string) -> () => number` | L79 | 3 |
| `sampleSanctuaryElevation` | `sampleSanctuaryElevation(worldX: number, worldZ: number, seedPhase = 0) -> number` | L92 | 3 |
| `computePlotValuationHeat` | `computePlotValuationHeat(price: number, allPrices: readonly number[]) -> number` | L106 | 2 |
| `formatMonumentKind` | `formatMonumentKind(kind: MonumentKind) -> string` | L128 | 1 |
| `buildCemeteryLayout` | `buildCemeteryLayout(seedId = 'default-sanctuary') -> CemeteryLayout3D` | L148 | 3 |
| `isClearOfPlots` | `isClearOfPlots(wx: number, wz: number, minDist: number) -> boolean` | L194 | 0 |

### Types & Interfaces
- `type MonumentKind` (L3)
- `type StoneTone` (L4)
- `type SanctuaryTreeKind` (L5)
- `interface PlotPlacement3D` (L7)
- `interface SanctuaryTreePlacement` (L17)
- `interface LanternPlacement` (L27)
- `interface PathStonePlacement` (L34)
- `interface FencePillarPlacement` (L43)
- `interface CemeteryLayout3D` (L51)

## [`frontend/src/cemetery3d/domain/clustering.ts`](../frontend/src/cemetery3d/domain/clustering.ts)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `zoomDistanceToThreshold` | `zoomDistanceToThreshold(distance: number, minDist: number, maxDist: number) -> number` | L13 | 4 |
| `maxPairwiseAngularDistance` | `maxPairwiseAngularDistance(sites: readonly GeoPoint[]) -> number` | L21 | 1 |
| `computeFramingDistance` | `computeFramingDistance()` | L38 | 2 |
| `computeNextDetailDistance` | `computeNextDetailDistance()` | L61 | 2 |
| `splitsAt` | `splitsAt(dist: number) -> boolean` | L81 | 0 |
| `computeSphericalCentroid` | `computeSphericalCentroid(sites: readonly CemeterySite[]) -> GeoPoint` | L103 | 1 |
| `findNearestClusterIndex` | `findNearestClusterIndex()` | L126 | 1 |
| `clusterCemeteries` | `clusterCemeteries()` | L148 | 5 |

## [`frontend/src/cemetery3d/domain/continents.ts`](../frontend/src/cemetery3d/domain/continents.ts)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `toRing` | `toRing(coords: ReadonlyArray<readonly [number, number]>) -> readonly GeoPoint[]` | L12 | 0 |
| `getRingBounds` | `getRingBounds(ring: readonly GeoPoint[]) -> PolygonBounds` | L360 | 1 |
| `isPointInRing` | `isPointInRing(point: GeoPoint, ring: readonly GeoPoint[]) -> boolean` | L380 | 1 |
| `isPointOnLand` | `isPointOnLand()` | L413 | 5 |

### Types & Interfaces
- `type LandmassKind` (L3)
- `interface ContinentPolygon` (L5)
- `interface PolygonBounds` (L351)

## [`frontend/src/cemetery3d/domain/coordinates.ts`](../frontend/src/cemetery3d/domain/coordinates.ts)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `latLonToCartesian` | `latLonToCartesian(lat: number, lon: number, radius: number) -> Vec3` | L9 | 8 |
| `angularDistance` | `angularDistance(a: GeoPoint, b: GeoPoint) -> number` | L25 | 8 |

## [`frontend/src/cemetery3d/domain/environment.ts`](../frontend/src/cemetery3d/domain/environment.ts)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `hashSeed` | `hashSeed(input: string) -> number` | L93 | 3 |
| `createPrng` | `createPrng(seedStr: string) -> () => number` | L102 | 3 |
| `offsetGeoPoint` | `offsetGeoPoint(origin: GeoPoint, eastRad: number, northRad: number) -> GeoPoint` | L112 | 3 |
| `isFootprintOnLand` | `isFootprintOnLand(center: GeoPoint, radiusRad: number) -> boolean` | L121 | 2 |
| `isFarFromSites` | `isFarFromSites(point: GeoPoint, sites: readonly CemeterySite[], minRad: number) -> boolean` | L137 | 4 |
| `computeCityDetailReveal` | `computeCityDetailReveal()` | L144 | 2 |
| `smoothRiverWaypoints` | `smoothRiverWaypoints()` | L485 | 1 |
| `buildOnLandRivers` | `buildOnLandRivers(sites: readonly CemeterySite[]) -> RiverFeature[]` | L513 | 2 |
| `buildPlanetMacroRelief` | `buildPlanetMacroRelief()` | L549 | 2 |
| `toLocalTangent2D` | `toLocalTangent2D(origin: GeoPoint, target: GeoPoint, cosLat: number) -> LocalPoint2D` | L740 | 2 |
| `pointToSegmentDist2D` | `pointToSegmentDist2D()` | L747 | 1 |
| `buildCityMicroEnvironment` | `buildCityMicroEnvironment()` | L771 | 2 |
| `nearestHubDist` | `nearestHubDist(e: number, n: number) -> number` | L914 | 0 |

### Types & Interfaces
- `type TreeShade` (L6)
- `type BuildingKind` (L7)
- `type BuildingPalette` (L16)
- `interface MountainFeature` (L18)
- `interface LakeFeature` (L25)
- `interface TreeFeature` (L31)
- `interface RiverPoint` (L38)
- `interface RiverFeature` (L42)
- `interface SanctuaryHaloFeature` (L48)
- `interface CityBuilding` (L54)
- `interface PlanetMacroRelief` (L65)
- `interface CityMicroEnvironment` (L73)
- `interface MountainRangeSeed` (L155)
- `interface RiverSeed` (L279)
- `interface LocalPoint2D` (L647)
- `interface LocalRiverSegment2D` (L652)
- `interface LandmarkSeed` (L660)

## [`frontend/src/cemetery3d/domain/types.ts`](../frontend/src/cemetery3d/domain/types.ts)

### Types & Interfaces
- `interface GeoPoint` (L2)
- `interface Vec3` (L8)
- `interface CemeterySite` (L15)
- `interface PlanetCluster` (L22)
- `interface PlotCoord` (L30)
- `interface CemeteryPlot` (L36)

## [`frontend/src/cemetery3d/infrastructure/cemeteryScene.ts`](../frontend/src/cemetery3d/infrastructure/cemeteryScene.ts)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `hashPhase` | `hashPhase(seedId: string) -> number` | L71 | 1 |
| `buildSanctuaryIslandGeometry` | `buildSanctuaryIslandGeometry(islandRadius: number, seedPhase: number) -> THREE.BufferGeometry` | L80 | 1 |
| `buildMonumentGroup` | `buildMonumentGroup()` | L162 | 1 |
| `createCemeteryScene` | `createCemeteryScene()` | L253 | 1 |
| `cancelCameraGlide` | `cancelCameraGlide() -> void` | L516 | 0 |
| `markDirty` | `markDirty() -> void` | L520 | 0 |
| `pickPlotAtClientPos` | `pickPlotAtClientPos(clientX: number, clientY: number) -> PlotCoord \| null` | L533 | 2 |
| `onPointerDown` | `onPointerDown(ev: PointerEvent) -> void` | L546 | 0 |
| `onPointerMove` | `onPointerMove(ev: PointerEvent) -> void` | L551 | 0 |
| `onPointerUp` | `onPointerUp(ev: PointerEvent) -> void` | L561 | 0 |
| `applyValuationVisuals` | `applyValuationVisuals() -> void` | L579 | 1 |
| `step` | `step(deltaSeconds = 1 / 60) -> void` | L630 | 7 |
| `loop` | `loop(timestamp: number) -> void` | L669 | 0 |

### Types & Interfaces
- `type CemeteryLayout3D` (L7)
- `type MonumentKind` (L8)
- `type PlotPlacement3D` (L9)
- `type StoneTone` (L10)
- `interface CemeterySceneOptions` (L14)
- `interface ProjectedPlotAnchor` (L23)
- `interface CemeterySceneController` (L30)
- `interface PlotVisualNode` (L45)

## [`frontend/src/cemetery3d/infrastructure/planetScene.ts`](../frontend/src/cemetery3d/infrastructure/planetScene.ts)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `buildCityCenterList` | `buildCityCenterList() -> readonly GeoPoint[]` | L93 | 0 |
| `targetEdgeLimitForMidpoint` | `targetEdgeLimitForMidpoint(midLat: number, midLon: number) -> number` | L113 | 1 |
| `createStarfield` | `createStarfield(starCount: number, minRadius: number, maxRadius: number) -> THREE.Points` | L127 | 1 |
| `computeSignedRingArea2D` | `computeSignedRingArea2D(ring: readonly GeoPoint[]) -> number` | L149 | 1 |
| `ensureCounterClockwiseRing` | `ensureCounterClockwiseRing(ring: readonly GeoPoint[]) -> GeoPoint[]` | L160 | 1 |
| `makeEdgeKey` | `makeEdgeKey(a: number, b: number) -> string` | L164 | 2 |
| `edgeLengthDeg` | `edgeLengthDeg(verts: readonly GeoPoint[], i: number, j: number) -> number` | L168 | 1 |
| `collectBoundaryChain` | `collectBoundaryChain()` | L172 | 1 |
| `refineTriangulationConformingly` | `refineTriangulationConformingly()` | L187 | 1 |
| `considerEdge` | `considerEdge(u: number, v: number) -> void` | L201 | 0 |
| `landColorForLatitude` | `landColorForLatitude(lat: number, kind: LandmassKind, isCoastSkirt: boolean) -> THREE.Color` | L275 | 1 |
| `buffersToGeometry` | `buffersToGeometry(buffers: GeometryBuffers, radiusScale: number) -> THREE.BufferGeometry` | L297 | 1 |
| `addIndexedVertex` | `addIndexedVertex()` | L314 | 8 |
| `addOrientedIndexedTriangle` | `addOrientedIndexedTriangle()` | L325 | 8 |
| `buildUnitContinentsBuffers` | `buildUnitContinentsBuffers()` | L345 | 1 |
| `buildTangentBasis` | `buildTangentBasis(lat: number, lon: number) -> TangentBasis` | L452 | 5 |
| `tangentOffsetOnSphere` | `tangentOffsetOnSphere()` | L461 | 6 |
| `appendBoxPrismOnSphere` | `appendBoxPrismOnSphere()` | L502 | 1 |
| `appendBuildingGeometry` | `appendBuildingGeometry()` | L591 | 1 |
| `appendMountainGeometry` | `appendMountainGeometry()` | L805 | 1 |
| `appendLakeGeometry` | `appendLakeGeometry()` | L893 | 2 |
| `appendRiverGeometry` | `appendRiverGeometry()` | L961 | 1 |
| `appendSanctuaryHaloGeometry` | `appendSanctuaryHaloGeometry()` | L1119 | 1 |
| `appendTreeGeometry` | `appendTreeGeometry()` | L1149 | 2 |
| `buildUnitMacroTerrainBuffers` | `buildUnitMacroTerrainBuffers() -> GeometryBuffers` | L1186 | 1 |
| `buildUnitCityDetailBuffers` | `buildUnitCityDetailBuffers() -> GeometryBuffers` | L1213 | 1 |
| `updateCityDetailVisibility` | `updateCityDetailVisibility()` | L1234 | 2 |
| `buildSceneObjects` | `buildSceneObjects(planetRadius: number) -> ` | L1248 | 1 |
| `advanceCameraFlyTo` | `advanceCameraFlyTo()` | L1336 | 1 |
| `updateDynamicCameraAndControls` | `updateDynamicCameraAndControls()` | L1369 | 2 |
| `createPlanetScene` | `createPlanetScene()` | L1393 | 2 |
| `cancelFlyTo` | `cancelFlyTo() -> void` | L1434 | 0 |
| `markDirty` | `markDirty() -> void` | L1437 | 0 |
| `step` | `step(deltaSeconds = 1 / 60) -> void` | L1447 | 7 |
| `loop` | `loop(timestamp: number) -> void` | L1470 | 0 |

### Types & Interfaces
- `type BuildingPalette` (L10)
- `type CityBuilding` (L11)
- `type LakeFeature` (L12)
- `type MountainFeature` (L13)
- `type RiverFeature` (L14)
- `type SanctuaryHaloFeature` (L15)
- `type TreeFeature` (L16)
- `type TreeShade` (L17)
- `interface PlanetSceneOptions` (L21)
- `interface ProjectedCluster` (L31)
- `interface PlanetSceneController` (L38)
- `interface GeometryBuffers` (L48)
- `interface IndexedMeshAccumulator` (L54)
- `interface TangentBasis` (L60)

## [`frontend/src/components/PersonaChatDrawer.test.ts`](../frontend/src/components/PersonaChatDrawer.test.ts)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `makeSseResponse` | `makeSseResponse(frames: string[]) -> Response` | L6 | 1 |
| `mountDrawer` | `mountDrawer(personaId = 'plot-0-0', plotLabel = '1 / 1')` | L30 | 0 |

## [`frontend/src/components/TombManagerModal.test.ts`](../frontend/src/components/TombManagerModal.test.ts)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `flush` | `flush()` | L16 | 1 |
| `mountModal` | `mountModal(open = true)` | L22 | 0 |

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
| `parseSseBlock` | `parseSseBlock(block: string) -> PersonaChatStreamEvent \| null` | L35 | 1 |
| `consumeSseBody` | `consumeSseBody()` | L52 | 1 |
| `streamPersonaChat` | `streamPersonaChat(options: StreamPersonaChatOptions) -> Promise<void>` | L79 | 1 |

### Types & Interfaces
- `interface Citation` (L1)
- `interface PersonaReply` (L6)
- `type PersonaChatStreamEvent` (L14)
- `interface ChatHistoryTurn` (L21)
- `interface StreamPersonaChatOptions` (L26)

## [`frontend/tests/App.test.ts`](../frontend/tests/App.test.ts)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `mountApp` | `mountApp(authenticated = true)` | L109 | 1 |
| `mount` | `mount(authenticated = true)` | L134 | 7 |

## [`frontend/tests/cemetery3d/PlanetView.test.ts`](../frontend/tests/cemetery3d/PlanetView.test.ts)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `mountPlanetView` | `mountPlanetView(onEnterCemetery?: (site: CemeterySite)` | L57 | 0 |
