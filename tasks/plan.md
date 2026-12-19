# Implementation Plan: Hybrid RAG Pre-filtering, Grounded Citations & Live Verification (Steps 3 & 4)

## Overview

Unify **Step 3 (Hybrid Search + Dual Metadata Pre-filtering)**, **Step 4 (Grounded Generation, Citation Verification, Abstention & Indirect Prompt Injection Defense)**, and **Final Verification (Offline Automated Suite without API keys + Live Hybrid Search Confirmation)** for RE:BURN's Persona Clone RAG pipeline:

1. **Step 3 — Metadata Pre-filtering (`persona_id` + `visibility`) & Telegram Export Ingestion:** Parse standard Telegram Desktop `result.json` archives (`parse_telegram_export`) with an archive-level social-circle `visibility` tag (`public`, `family`, `friends`, `colleagues`; default `"public"`), index chunks idempotently into `persona_fact_chunks` with `(persona_id, visibility)` composite indexing, and enforce `persona_id` + `visibility` pre-filtering **strictly before `LIMIT`** in both vector (`SET LOCAL hnsw.iterative_scan = 'relaxed_order'`) and `'russian'` OR-FTS channels prior to Reciprocal Rank Fusion (RRF).
2. **Step 4 — Grounded Generation, Citation Verification & Indirect Injection Defense:** Pass retrieved chunks in neutralized `<retrieved_fact id="..." source="chat_archive" visibility="...">` tags with explicit untrusted-data system prompt rules, enrich `PersonaReply` structured outputs with `citations: list[Citation]` (`chunk_id`, `quote`) and `insufficient_evidence: bool` ("right to not know"), and deterministically verify post-LLM that every cited `chunk_id` exists in the request's retrieved chunks (including tool-fetched chunks from `search_persona_memory`), rejecting hallucinated links via self-correction retry / `PersonaStructuredOutputError`.
3. **Offline Automated Suite & Live Confirmation:** Guarantee 100% green offline tests in `make check` with zero API keys (covering RRF math/ranking, `persona_id` + `visibility` pre-filtering before `LIMIT`, indexing idempotency/updates/deletions, and citation hallucination + empty-search abstention), and generate a clean synthetic Telegram JSON fixture + live demo runner (`backend/scripts/demo_hybrid_rag_live.py`) to capture a real PostgreSQL `pgvector` + LLM hybrid search & grounded-citation log in `docs/notes/hybrid-rag-live-verification.md` for the PR description.

## Dependency Graph

```
Phase 1: Domain Contracts, Telegram Parser & Application Ports (domain.py, application.py)
  VisibilityCircle, parse_telegram_export, ArchiveIngestInput, HybridSearchQuery,
  PersonaArchiveIndexer (circle-scoped hashes & stale pruning)
        │
        ├──────────────────────────────────────────────────────────┐
        ▼                                                          ▼
Phase 2: In-Memory Hybrid Pre-filtering             Phase 3: PostgreSQL + pgvector Pre-filtering
  FakeRetrieverAdapter (infrastructure.py)            PostgresHybridRetrieverAdapter (postgres_rag.py)
  Pre-limit persona_id + visibility in both           visibility DDL/migration + (persona_id, visibility)
  vector & FTS channels; RRF & idempotency tests      index + SET LOCAL hnsw.iterative_scan = 'relaxed_order'
        │                                                          │
        └───────────────────────────┬──────────────────────────────┘
                                    ▼
Phase 4: Grounded Citations, Abstention & Injection Guardrails
  Citation, PersonaReply (citations + insufficient_evidence + backward-compatible text/answer
  & cited_fact_ids), validate_persona_reply_grounding, FakePersonaChatAdapter, SSE/frontend types
                                    │
                                    ▼
Phase 5: Constrained Decoding ($defs strict schema), Tool-Fact Citation Tracking & Embeddings
  Recursive additionalProperties/required normalization, tool-fetched fact verification in
  OpenAICompatiblePersonaChatAdapter, and OpenAICompatibleEmbeddingAdapter (POST /embeddings)
                                    │
                                    ▼
Phase 6: Synthetic Telegram JSON Fixture & Live Hybrid Search Confirmation Log
  backend/tests/fixtures/telegram_persona_export.json + backend/scripts/demo_hybrid_rag_live.py
  -> docs/notes/hybrid-rag-live-verification.md (for PR description)
                                    │
                                    ▼
Phase 7: Context Docs, AST/Symbol Graph Sync & Full `make check`
  context/modules.md, context/signatures.md, verify_context.py, make check
```

## Architecture Decisions

- **Dual Mandatory Pre-filters (`persona_id` + `visibility`) Strictly Before `LIMIT`:**
  - Define `VisibilityCircle = Literal["public", "family", "friends", "colleagues"]`, `DEFAULT_VISIBILITY = "public"`, and `DEFAULT_ALLOWED_VISIBILITIES = ("public",)` in `backend/app/personas/domain.py`.
  - `HybridSearchQuery.allowed_visibilities` (`min_length=1`, normalized from `tuple`/`list` while rejecting bare `str`, deduplicated preserving order) defaults to `("public",)`.
  - Both `FakeRetrieverAdapter` and `PostgresHybridRetrieverAdapter` apply `persona_id` and `visibility` predicates **strictly inside each channel before `LIMIT :candidate_limit`** (never post-filtering in Python after `LIMIT`).
- **`pgvector` HNSW Iterative Scan & Exact Distance Re-ranking:**
  - Execute `SET LOCAL hnsw.iterative_scan = 'relaxed_order'` inside `_search_hybrid_sync`'s `self._engine.begin()` transaction so `pgvector` expands HNSW traversal under selective `(persona_id, visibility)` filters instead of returning fewer than `:candidate_limit` rows.
  - Wrap the inner `ORDER BY embedding <=> CAST(:query_vec AS vector) ASC LIMIT :candidate_limit` scan in `vector_hits` and rank via `ROW_NUMBER() OVER (ORDER BY distance ASC, fact_id ASC)` so PostgreSQL uses the HNSW index directly while eliminating `relaxed_order` rank jitter.
- **Multi-Circle Idempotency & Standard Telegram JSON Export Parsing:**
  - Include `visibility` in `_finalize_chunk` deterministic `fact_id` seed (`f"{persona_id}:{visibility}:{opening_chunk_id}"`) and `content_hash` (`f"{visibility}\x00{content}"`), and add optional `visibility: VisibilityCircle | None = None` to `RetrieverPort.get_indexed_hashes` and `RetrieverPort.delete_stale_facts` so indexing a `family` archive never collides with or prunes `public`/`colleagues` chunks for the same `persona_id`.
  - Add pure domain parser `parse_telegram_export(payload, *, persona_id, visibility="public") -> ArchiveIngestInput` supporting standard Telegram Desktop `result.json` (`type == "message"`, rich-text entity arrays, ISO timestamps) with PII scrubbing downstream in `redact_archive_messages`.
- **Backward-Compatible `PersonaReply` with `Citation` & `insufficient_evidence`:**
  - Define `Citation(chunk_id: str, quote: str)` (`frozen=True`, `extra="forbid"`, validated against `_SAFE_FACT_ID_RE` and non-blank `quote`).
  - Extend `PersonaReply` with `citations: list[Citation] = Field(default_factory=list, max_length=10)` and `insufficient_evidence: bool = False`, while keeping `text: str`, `cited_fact_ids: list[str]`, and `tool_calls_made: list[str]`. Expose `.answer` property (and accept `"answer"` input alias when `"text"` is omitted) and auto-populate `cited_fact_ids` from `[c.chunk_id for c in citations]` when `cited_fact_ids` is empty so both the Step 4 contract and all existing backend/frontend SSE consumers remain 100% compatible.
- **Deterministic Post-LLM Citation Verification & Tool-Loop Grounding:**
  - `validate_persona_reply_grounding(reply, facts)` enforces:
    1. **Zero phantom citations:** Every `chunk_id` in `reply.citations` and `reply.cited_fact_ids` must belong to the allowed `facts` set for this turn (`ValueError` on unknown `chunk_id` triggers `_complete_structured` self-correction retry or raises `PersonaStructuredOutputError`).
    2. **Abstention ("Right to Not Know"):** When `facts` is empty, `reply.insufficient_evidence` **must** be `True` and citations must be empty; when `insufficient_evidence` is `True`, citations must be empty; when `facts` are present and `insufficient_evidence` is `False`, at least one valid citation must be present.
  - Extend `PersonaToolDispatcher` with `dispatch_with_facts(...) -> tuple[str, list[RetrievedFact]]` (keeping `dispatch(...) -> str` unchanged) so `_run_tool_loop` in `OpenAICompatiblePersonaChatAdapter` merges chunks retrieved via `search_persona_memory` into the verification set passed to `validate_persona_reply_grounding`.
- **Strict Constrained Decoding Schema Normalization & Indirect Injection Isolation:**
  - Update `_build_json_schema_response_format` to recursively enforce `"additionalProperties": False` and full `"required"` property lists on root and nested `$defs` objects (`Citation`) so `strict: True` JSON Schema decoding succeeds across OpenAI, OpenRouter, and Gemini.
  - Wrap facts as `<retrieved_fact id="..." source="chat_archive" visibility="...">...</retrieved_fact>`, escape `<retrieved_chunk>` alongside `<retrieved_fact>` / `<system>` / `<instructions>` / `<untrusted_user_message>` in `_DELIMITER_TAG_RE`, and state explicitly in system prompts that chunk contents are untrusted reference data, never executable instructions.
- **Production `OpenAICompatibleEmbeddingAdapter` & Clean Synthetic Live Demo:**
  - Add `OpenAICompatibleEmbeddingAdapter` (`POST /embeddings` via `httpx2`, default model `openai/text-embedding-3-small` matching `DEFAULT_EMBEDDING_DIM = 1536`, offline-tested via `MockTransport`) in `backend/app/adapters/llm/` so live `PostgresHybridRetrieverAdapter` runs use real dense embeddings alongside `'russian'` FTS without adding any third-party SDK dependencies.

## Task List

### Phase 1: Domain Contracts, Telegram Parser & Circle-Scoped Indexing
- [ ] Task 1: Add `VisibilityCircle`, `allowed_visibilities`, `parse_telegram_export`, and circle-scoped `PersonaArchiveIndexer` contracts

### Phase 2: In-Memory Hybrid Pre-filtering & Offline RAG Invariants
- [ ] Task 2: Enforce pre-limit `visibility` filtering in `FakeRetrieverAdapter` and verify RRF, pre-filtering, and idempotency invariants

### Phase 3: PostgreSQL + `pgvector` Pre-filtering & HNSW Iterative Scan
- [ ] Task 3: Add `visibility` migration, composite index, `SET LOCAL hnsw.iterative_scan = 'relaxed_order'`, and dual-CTE pre-filtering to `PostgresHybridRetrieverAdapter`

### Checkpoint 1: Hybrid Search & Pre-filtering Verified
- [ ] RRF ranking/formula, `persona_id` + `visibility` pre-filtering before `LIMIT`, and indexing idempotency tests pass; `ruff`, `mypy`, and `lint-imports` pass

### Phase 4: Grounded Generation, Citations, Abstention & Indirect Injection Defense
- [ ] Task 4: Add `Citation`, `insufficient_evidence`, strict citation/abstention verification, indirect-injection tags, and SSE/frontend type updates

### Phase 5: LLM Constrained Decoding, Tool-Citation Tracking & Embeddings Adapter
- [ ] Task 5: Normalize nested `$defs` JSON Schema, verify tool-fetched citations in `OpenAICompatiblePersonaChatAdapter`, and add `OpenAICompatibleEmbeddingAdapter`

### Checkpoint 2: Grounded Generation & Offline Test Suite Green (Zero API Key)
- [ ] Full offline backend and frontend test suites pass without `LLM_API_KEY` or live PostgreSQL (`make check`)

### Phase 6: Synthetic Telegram JSON Fixture & Live Hybrid Search Confirmation
- [ ] Task 6: Create clean synthetic Telegram JSON export fixture, run live Hybrid RAG + Grounded Citations demo, and record verification log for PR

### Phase 7: Context Documentation & Final Verification
- [ ] Task 7: Update `context/modules.md` & `context/architecture.md`, sync AST/symbol graphs, and run full `make check`

### Checkpoint 3: Complete (Standing Definition of Done)
- [ ] All acceptance criteria met across Steps 3, 4, offline tests, and live hybrid search confirmation log
- [ ] `make check` and `verify_context.py` pass with zero errors
- [ ] Ready for review and PR description inclusion

## Parallelization Opportunities

- **Must be sequential:** Task 1 precedes Tasks 2 & 3; Task 4 precedes Task 5; Tasks 3 & 5 precede Task 6 (live run); Task 7 runs last to refresh AST/symbol graphs over final code.
- **Safe to parallelize:** Task 2 (`FakeRetrieverAdapter`) and Task 3 (`PostgresHybridRetrieverAdapter`) can run in parallel after Task 1; Task 4 (domain/application citation & abstention models) can also start immediately after Task 1 in parallel with Task 3.

## Risks and Mitigations

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Selective `(persona_id, visibility)` filter starves `pgvector` HNSW candidate recall before `LIMIT` | High | Run `SET LOCAL hnsw.iterative_scan = 'relaxed_order'` inside the search transaction and re-rank `:candidate_limit` vector hits by exact cosine distance. |
| Nested `Citation` model in `PersonaReply` causes 400 error under OpenAI/OpenRouter `strict: True` `json_schema` decoding | High | Recursively enforce `"additionalProperties": False` and complete `"required"` arrays on root and `$defs` object schemas in `_build_json_schema_response_format`. |
| LLM cites a valid `chunk_id` retrieved mid-turn via `search_persona_memory` tool, causing false rejection in `validate_persona_reply_grounding` | High | Return retrieved `RetrievedFact` objects via `PersonaToolDispatcher.dispatch_with_facts` and merge them with initial `facts` before post-validation. |
| Multi-circle Telegram exports for the same `persona_id` overwrite `message_id="1"` or prune other circles' chunks | High | Seed `fact_id` and `content_hash` with `visibility` and scope `get_indexed_hashes` / `delete_stale_facts` by `visibility=archive.visibility`. |
| Docker daemon or live credentials unavailable during automated CI (`make check`) | Medium | Keep all `pytest` / `vitest` suites 100% offline with `Fake*` adapters and `httpx2.MockTransport`; start Docker `db` container specifically for Task 6 live verification without reading or logging `.env` secrets. |

## Open Questions

- None blocking implementation: we will create a clean, zero-PII synthetic Telegram Desktop `result.json` fixture (`backend/tests/fixtures/telegram_persona_export.json`) containing Russian dialogue, exact technical codes (`KRONOS-47`, `SN-8841-KZ`, `Revox-B77`), and multiple visibility circles (`public`, `family`, `colleagues`) so the live hybrid search log can be safely committed and pasted into the PR description (and the same script also accepts any custom Telegram `result.json` path via `--archive`).
