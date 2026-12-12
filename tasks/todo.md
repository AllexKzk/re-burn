# Task Checklist: LLM Tool Calling, Security & Persona Chat SSE

## Phase 0: Documentation

## Task 1: Document Model/Knowledge Distillation note in `docs/`
**Description:** Create `docs/notes/distillation.md` capturing the idea and future plan for LLM distillation (e.g., distilling large-model persona extraction and grounded chat into smaller/cheaper models using Week 4–5 eval datasets and traces) so it is preserved in project documentation.
**Acceptance criteria:**
- [x] `docs/notes/distillation.md` exists and explains what will be distilled, why (cost/latency), and when (post-Week 4 Evals).
- [x] Linked from `context/index.md` if appropriate, without breaking `verify_context.py`.
**Verification:**
- [x] `python3 /Users/allexkzk/.agents/skills/codebase-context-generator/scripts/verify_context.py --root .` passes.
**Dependencies:** None
**Files likely touched:**
- `docs/notes/distillation.md`
- `context/index.md` (optional)
**Estimated scope:** XS (1-2 files)

---

## Phase 1: Tool Security Foundation & Read-Only Tools

## Task 2: Tool allowlist, strict Pydantic schemas, injection/traversal guards & output truncation
**Description:** Define the security primitives for Persona tool calling in `backend/app/personas/domain.py`: an explicit `ALLOWED_PERSONA_TOOLS` frozenset, strict Pydantic v2 argument models (`SearchPersonaMemoryArgs`, `SearchPersonaReactionsArgs`) with `extra="forbid"` and `strict=True`, path-traversal/control-tag rejection, and a deterministic `truncate_tool_output` helper.
**Acceptance criteria:**
- [x] Unknown tool names are rejected by allowlist check before any dispatch.
- [x] Invalid argument types, extra fields, out-of-range `limit`, or path-traversal/injection payloads (`../`, `<system>`, null bytes) raise validation errors before execution.
- [x] `truncate_tool_output` deterministically caps output length to `MAX_TOOL_OUTPUT_CHARS` with a clear truncation marker.
**Verification:**
- [x] `cd backend && uv run pytest tests/test_persona_tools.py` passes.
- [x] `cd backend && uv run mypy . && uv run ruff check . && uv run lint-imports` passes.
**Dependencies:** None
**Files likely touched:**
- `backend/app/personas/domain.py`
- `backend/tests/test_persona_tools.py`
**Estimated scope:** S (2 files)

## Task 3: Implement `search_persona_memory` and `search_persona_reactions` tools with ports & offline fakes
**Description:** Define `PersonaMemoryPort` and `PersonaReactionsPort` in `backend/app/personas/application.py` along with a `PersonaToolDispatcher` that enforces the allowlist, validates arguments, executes the two read-only tools strictly scoped to `persona_id`, and truncates outputs. Provide deterministic in-memory implementations in `backend/app/personas/infrastructure.py`.
**Acceptance criteria:**
- [x] `search_persona_memory` returns only biographical facts belonging to the active `persona_id`.
- [x] `search_persona_reactions` returns only emotional reactions / behavioral examples belonging to the active `persona_id` for the given `situation`.
- [x] `PersonaToolDispatcher` blocks any non-allowlisted tool and returns truncated JSON/text output.
**Verification:**
- [x] `cd backend && uv run pytest tests/test_persona_tools.py` passes.
- [x] `cd backend && uv run lint-imports` passes with zero contract violations.
**Dependencies:** Task 2
**Files likely touched:**
- `backend/app/personas/application.py`
- `backend/app/personas/infrastructure.py`
- `backend/tests/test_persona_tools.py`
**Estimated scope:** M (3 files)

### Checkpoint: After Tasks 1–3
- [x] `cd backend && uv run ruff check . && uv run mypy . && uv run lint-imports && uv run pytest` passes.

---

## Phase 2: Bounded LLM Tool-Calling Loop

## Task 4: Extend `OpenAICompatibleLLMClient` for `tools` and `tool_calls`
**Description:** Update `OpenAICompatibleLLMClient.chat_completion` in `backend/app/adapters/llm/client.py` to optionally accept `tools` (OpenAI tool schemas) and `tool_choice`, and parse `choices[0].message.tool_calls` into a typed `LLMToolCall` list on `LLMCompletionResult` (allowing `content` to be empty/None when `tool_calls` are present).
**Acceptance criteria:**
- [x] Existing `chat_completion` callers work unchanged when `tools` is omitted.
- [x] When the LLM returns `tool_calls`, `LLMCompletionResult.tool_calls` contains parsed `(id, name, arguments_json)` without raising `LLMEmptyResponseError`.
- [x] Secret redaction and safe telemetry logging still hold.
**Verification:**
- [x] `cd backend && uv run pytest tests/test_llm_adapter.py` passes (including new tool-call transport tests).
- [x] `cd backend && uv run mypy . && uv run ruff check .` passes.
**Dependencies:** None
**Files likely touched:**
- `backend/app/adapters/llm/client.py`
- `backend/tests/test_llm_adapter.py`
**Estimated scope:** S (2 files)

## Task 5: Implement bounded `max_tool_rounds` (3) loop in `OpenAICompatiblePersonaChatAdapter`
**Description:** Integrate `PersonaToolDispatcher` into `OpenAICompatiblePersonaChatAdapter.generate_reply` (in `backend/app/adapters/llm/personas.py`) with a hard `MAX_TOOL_ROUNDS = 3` limit. On each tool-call round, validate via allowlist + Pydantic schema, execute, append `tool` role message with truncated output, and record `tool_calls_made` in `PersonaReply`.
**Acceptance criteria:**
- [x] Agent loop executes valid tool calls up to `max_tool_rounds=3` and then produces a grounded `PersonaReply`.
- [x] Exceeding `max_tool_rounds` stops tool execution and either requests a final non-tool answer or raises `PersonaStructuredOutputError`.
- [x] Invalid tool name or invalid arguments from the LLM are rejected before execution and never crash the server.
**Verification:**
- [x] `cd backend && uv run pytest tests/test_llm_adapter.py tests/test_persona_tools.py` passes using `MockTransport`.
- [x] `cd backend && uv run mypy . && uv run ruff check . && uv run lint-imports` passes.
**Dependencies:** Task 3, Task 4
**Files likely touched:**
- `backend/app/adapters/llm/personas.py`
- `backend/tests/test_llm_adapter.py`
**Estimated scope:** S (2 files)

### Checkpoint: After Tasks 4–5
- [x] `make check` passes completely.
- [x] Multi-round tool calling, `max_tool_rounds=3`, and tool security guards are verified offline.

---

## Phase 3: SSE Streaming for Persona Chat

## Task 6: Add `POST /personas/{persona_id}/chat/stream` SSE endpoint in FastAPI
**Description:** Add a FastAPI SSE endpoint (`StreamingResponse(..., media_type="text/event-stream")`) in `backend/app/main.py` (or a dedicated `app/personas/router.py` mounted in `main.py`). Validate input with `PersonaChatQuery`, stream `status`, `tool_call`, `delta`, `done`, and `error` SSE events, and wire `PersonaChatPort` (using `OpenAICompatibleLLMClient` when `LLM_API_KEY` is configured or a safe fallback/dependency injection for tests).
**Acceptance criteria:**
- [x] `POST /personas/{persona_id}/chat/stream` returns `200` with `text/event-stream` and valid `data: {...}\n\n` SSE frames.
- [x] Invalid input (`user_message` too long, blank, or invalid `persona_id`) returns `422`.
- [x] Errors during streaming emit a sanitized `error` SSE event without leaking secrets or stack traces.
**Verification:**
- [x] `cd backend && uv run pytest tests/test_persona_chat_sse.py` passes.
- [x] `cd backend && uv run mypy . && uv run ruff check . && uv run lint-imports` passes.
**Dependencies:** Task 5
**Files likely touched:**
- `backend/app/main.py` (or `backend/app/personas/router.py`)
- `backend/tests/test_persona_chat_sse.py`
**Estimated scope:** M (2-3 files)

## Task 7: Add Persona Chat SSE client & drawer UI in `frontend/`
**Description:** Create a typed SSE stream consumer in `frontend/src/` (using `fetch` + `ReadableStream` to parse `text/event-stream` frames) and add a minimal Persona Chat panel/drawer in `App.vue` (or a dedicated component) so users can send a message to a selected plot's persona and see live status, tool calls, and streamed reply.
**Acceptance criteria:**
- [x] Frontend parses `status`, `tool_call`, `delta`, `done`, and `error` SSE events cleanly.
- [x] Users can type a message, see streaming updates, and see cited facts / tool calls made.
- [x] Vitest unit tests cover SSE frame parsing and error handling.
**Verification:**
- [x] `cd frontend && npm run typecheck && npm run lint && npm run lint:arch && npm run test` passes.
**Dependencies:** Task 6
**Files likely touched:**
- `frontend/src/personas/chatStream.ts`
- `frontend/src/App.vue`
- `frontend/src/personas/chatStream.test.ts`
**Estimated scope:** M (3-4 files)

## Task 8: Final Verification & Context/Symbol Graph Sync
**Description:** Run the full `make check` suite and refresh AST/symbol/dependency graphs per `AGENTS.md` Section 5.
**Acceptance criteria:**
- [x] `make check` exits 0 across backend and frontend.
- [x] `ast_scanner.py`, `dependency_graph.py`, `symbol_graph.py`, and `verify_context.py` complete with zero errors.
**Verification:**
- [x] `make check`
- [x] `python3 /Users/allexkzk/.agents/skills/codebase-context-generator/scripts/verify_context.py --root .`
**Dependencies:** Task 7
**Files likely touched:**
- `context/signatures.md`
- `.context_cache/*`
**Estimated scope:** XS
