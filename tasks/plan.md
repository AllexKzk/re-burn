# Implementation Plan: LLM Tool Calling, Security Guardrails & Persona Chat SSE

## Overview

Currently, RE:BURN has an implemented `OpenAICompatibleLLMClient` (`backend/app/adapters/llm/client.py`) and structured-output adapters (`OpenAICompatiblePersonaExtractorAdapter`, `OpenAICompatiblePersonaChatAdapter` in `backend/app/adapters/llm/personas.py`), but **no live FastAPI endpoints call the LLM yet**, there is **no tool-calling loop**, and there is **no SSE streaming**.

This plan breaks the next stage into small, verifiable vertical slices:
1. Record the **Model/Knowledge Distillation** note in `docs/` so it is tracked for future cost/latency optimization.
2. Build a **secured, read-only Tool Calling subsystem** for `Persona Clone Agent` with an explicit **allowlist**, strict **Pydantic argument validation** (anti-injection / anti-path-traversal), **output truncation**, and a hard **`max_tool_rounds = 3`** limit.
3. Expose **SSE streaming** for Persona Chat (`POST /personas/{persona_id}/chat/stream`) and connect a lightweight chat UI in `frontend/`.

## Architecture Decisions

- **Selected RE:BURN Tools (Read-Only, strictly scoped to active `persona_id`):**
  1. `search_persona_memory(query, limit)` — searches biographical facts strictly scoped to the active `persona_id` (prevents cross-tenant leakage, LLM08).
  2. `search_persona_reactions(situation, limit)` — searches emotional reactions / behavioral examples from past chats for a given situation, strictly scoped to the active `persona_id` (no cemetery neighbor context exposed).
  - *Why these two:* Zero-Leakage from `wills`, no cross-domain `cemetery` exposure, strictly read-only (breaks Lethal Trifecta / LLM06), directly improves Persona Clone grounding and behavioral authenticity.
- **Security Controls Before Execution:**
  - **Allowlist:** Only `{"search_persona_memory", "search_persona_reactions"}` are registered; unknown tool names are rejected before dispatch.
  - **Strict Argument Schemas:** Pydantic v2 `BaseModel` with `ConfigDict(extra="forbid", strict=True)`, bounded lengths/ranges (`query` / `situation` 1..200 chars, `limit` 1..5), and explicit rejection of path-traversal (`..`, `/`, `\`, null bytes) and prompt-delimiter injection tags (`<system>`, etc.).
  - **Bounded Execution:** Hard `MAX_TOOL_ROUNDS = 3` in the agent loop and deterministic `MAX_TOOL_OUTPUT_CHARS` truncation on tool results.
- **SSE Protocol:**
  - `POST /personas/{persona_id}/chat/stream` returns `text/event-stream` with structured JSON events: `status` (e.g. searching/thinking), `tool_call` (tool name + redacted summary), `delta` (text chunks), `done` (final `PersonaReply` with `cited_fact_ids` & `tool_calls_made`), and `error`.
  - Uses `POST` + `fetch` `ReadableStream` on the frontend so user messages are not leaked in URL query strings.
- **Layering (ADR 0001):**
  - Pure validation, allowlist, truncation, and schemas live in `app/personas/domain.py` and `app/personas/application.py`.
  - `OpenAICompatibleLLMClient` tool-calling & SSE transport live in `app/adapters/llm/`.
  - Offline tests use `httpx2.MockTransport` and `Fake...` adapters (zero real network/LLM calls).

## Task List

### Phase 0: Documentation
- [ ] Task 1: Document Model/Knowledge Distillation note in `docs/notes/distillation.md`

### Phase 1: Tool Security Foundation & Read-Only Tools
- [ ] Task 2: Add tool allowlist, strict Pydantic argument schemas, injection/traversal guards, and output truncation
- [ ] Task 3: Implement `search_persona_memory` and `search_persona_reactions` tools with ports and offline fakes

### Checkpoint: Tool Security Foundation
- [ ] All unit tests for allowlist, schema validation, path traversal/injection rejection, and truncation pass (`pytest`, `mypy`, `ruff`, `lint-imports`)

### Phase 2: Bounded LLM Tool-Calling Loop
- [ ] Task 4: Extend `OpenAICompatibleLLMClient` to support OpenAI-compatible `tools` and `tool_calls`
- [ ] Task 5: Implement bounded `max_tool_rounds` (3) agent loop in `OpenAICompatiblePersonaChatAdapter`

### Checkpoint: Bounded Agent Loop
- [ ] Offline `MockTransport` tests verify multi-round tool calling, `max_tool_rounds=3` cutoff, and invalid tool-call rejection; `make check` passes

### Phase 3: SSE Streaming for Persona Chat
- [ ] Task 6: Add `POST /personas/{persona_id}/chat/stream` SSE endpoint in FastAPI backend
- [ ] Task 7: Add Persona Chat SSE client and drawer UI in `frontend/`
- [ ] Task 8: Refresh context & symbol graphs (`verify_context.py`) and run full `make check`

### Checkpoint: Complete
- [ ] All backend and frontend checks pass via `make check`
- [ ] Context and symbol graphs are up to date
- [ ] Ready for review

## Risks and Mitigations

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| LLM returns malformed tool arguments or unknown tool name | High | Validate against allowlist + strict Pydantic schema before execution; return structured error to model or fail safely without executing. |
| `import-linter` violation across `personas` layers | Medium | Keep pure schemas/allowlist/truncation in `personas/domain.py`, ports/dispatcher in `personas/application.py`, and adapters in `personas/infrastructure.py` / `adapters/llm/`. |
| LLM enters infinite tool-call loop | Medium | Enforce hard `MAX_TOOL_ROUNDS = 3` in the loop; force final answer or raise `PersonaStructuredOutputError` when exceeded. |
| SSE connection drops or errors mid-stream | Medium | Emit typed `error` SSE event without leaking secrets/stacktraces; handle abort cleanly on frontend. |

## Open Questions

- Should `POST /personas/{persona_id}/chat/stream` in MVP use an in-memory/seeded persona profile & facts store until PostgreSQL `pgvector` (Hybrid RAG) is connected, or wire directly to a minimal `personas` table? *(Plan assumes `PersonaMemoryPort` with an in-memory seeded/fake default in `main.py` so SSE + tools work immediately, ready to swap for `pgvector`.)*
- Should the LLM `delta` events in Phase 3 stream true token-by-token SSE from OpenRouter/OpenAI or stream structured chunks after tool resolution? *(Task 6 can emit `status`/`tool_call` events live per round and stream `delta` chunks, with true upstream token streaming if `stream=True` is added to `OpenAICompatibleLLMClient`.)*
