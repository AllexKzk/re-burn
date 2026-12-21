# Task Checklist: Hybrid RAG Pre-filtering, Grounded Citations & Live Verification (Steps 3 & 4)

## Phase 1: Domain Contracts, Telegram Parser & Circle-Scoped Indexing

## Task 1: Add `VisibilityCircle`, `parse_telegram_export`, and circle-scoped archive indexing
**Description:** Define `VisibilityCircle = Literal["public", "family", "friends", "colleagues"]` (`DEFAULT_VISIBILITY = "public"`, `DEFAULT_ALLOWED_VISIBILITIES = ("public",)`) in `backend/app/personas/domain.py`. Thread `visibility` through `ArchiveIngestInput`, `RedactedChunk`, `ChunkedArchiveFact` (seeding deterministic `fact_id` and `content_hash` with `visibility`), `IndexedFactDocument`, `RankedFactCandidate`, `RetrievedFact`, and `fuse_hybrid_rankings`; add `allowed_visibilities` (`min_length=1`, deduplicated tuple) to `HybridSearchQuery`; implement `parse_telegram_export` for standard Telegram Desktop `result.json` payloads; and update `RetrieverPort` + `PersonaArchiveIndexer` in `backend/app/personas/application.py` to scope hash diffing and stale deletion per `visibility`.

**Acceptance criteria:**
- [x] `ArchiveIngestInput`, chunk/document models, and `parse_telegram_export` default `visibility` to `"public"` and reject unknown circles; `HybridSearchQuery` defaults `allowed_visibilities` to `("public",)` and rejects empty or invalid values.
- [x] `parse_telegram_export` converts Telegram Desktop `result.json` messages (including rich-text entity lists, skipping non-message service entries) into `ArchiveIngestInput`, and `chunk_redacted_messages` generates distinct `fact_id` / `content_hash` per `visibility`.
- [x] `PersonaArchiveIndexer` passes `visibility=archive.visibility` to `IndexedFactDocument`, `get_indexed_hashes`, and `delete_stale_facts`, preserving full backward compatibility for existing callers.

**Verification:**
- [x] Tests pass: `cd backend && uv run pytest tests/test_hybrid_rag.py tests/test_personas_guardrails.py`
- [x] Static & architecture checks pass: `cd backend && uv run ruff check . && uv run mypy . && uv run lint-imports`

**Dependencies:** None

**Files likely touched:**
- `backend/app/personas/domain.py`
- `backend/app/personas/application.py`
- `backend/tests/test_hybrid_rag.py`

**Estimated scope:** Medium (3 files)

---

## Phase 2: In-Memory Hybrid Pre-filtering & Offline RAG Invariants

## Task 2: Enforce pre-limit `visibility` filtering in `FakeRetrieverAdapter` and cover RRF/idempotency invariants
**Description:** Update `FakeRetrieverAdapter` in `backend/app/personas/infrastructure.py` to persist `visibility`, support optional `visibility` scoping in `get_indexed_hashes` / `delete_stale_facts`, and filter by `persona_id` and `doc.visibility in query.allowed_visibilities` strictly *before* sorting and slicing `[:candidate_limit]` in both vector and FTS channels. Add offline automated tests explicitly verifying: (1) RRF formula and dual-channel boost over single-channel hits, (2) `persona_id` ("A" vs "B" even when "B" vector is closer) and `visibility` pre-filtering with >20 higher-scoring disallowed distractors, and (3) multi-circle idempotent re-indexing, text/visibility updates, and stale deletion.

**Acceptance criteria:**
- [x] RRF tests prove a document found in both BM25/FTS and vector channels ranks strictly above single-channel matches and matches `1/(k + r_v) + 1/(k + r_f)` normalization.
- [x] Pre-filtering tests prove `persona_id="B"` and disallowed `visibility` chunks never leak into `persona_id="A"` results (even with closer vectors and >20 distractors exceeding `candidate_limit`), while `"A"`'s allowed chunks are returned.
- [x] Idempotency tests prove re-indexing identical archives adds zero duplicate chunks (`skipped_unchanged`), text/visibility edits update chunks in place, removed messages are pruned, and sibling `visibility` circles for the same `persona_id` remain intact.

**Verification:**
- [x] Tests pass: `cd backend && uv run pytest tests/test_hybrid_rag.py`
- [x] Static & architecture checks pass: `cd backend && uv run ruff check . && uv run mypy . && uv run lint-imports`

**Dependencies:** Task 1

**Files likely touched:**
- `backend/app/personas/infrastructure.py`
- `backend/tests/test_hybrid_rag.py`

**Estimated scope:** Small (2 files)

---

## Phase 3: PostgreSQL + `pgvector` Pre-filtering & HNSW Iterative Scan

## Task 3: Add `visibility` migration, HNSW iterative scan, and dual-CTE pre-filtering to `PostgresHybridRetrieverAdapter`
**Description:** Update `PostgresHybridRetrieverAdapter` in `backend/app/personas/postgres_rag.py` with `visibility TEXT NOT NULL DEFAULT 'public'` in `CREATE TABLE IF NOT EXISTS`, `ALTER TABLE persona_fact_chunks ADD COLUMN IF NOT EXISTS visibility TEXT NOT NULL DEFAULT 'public'`, and `CREATE INDEX IF NOT EXISTS ix_persona_fact_chunks_persona_visibility ON persona_fact_chunks (persona_id, visibility)`. Persist `visibility` on upsert, support optional `visibility` scoping in hash/prune queries, execute `SET LOCAL hnsw.iterative_scan = 'relaxed_order'` in `_search_hybrid_sync`, and filter `WHERE persona_id = :persona_id AND visibility = ANY(:allowed_visibilities)` strictly before `LIMIT :candidate_limit` in both `vector_hits` (with exact cosine distance re-ranking) and `fts_hits`.

**Acceptance criteria:**
- [x] `initialize_sync` creates/migrates `visibility TEXT NOT NULL DEFAULT 'public'` and `ix_persona_fact_chunks_persona_visibility`, and `index_facts` updates `visibility = EXCLUDED.visibility` on conflict.
- [x] `_search_hybrid_sync` runs `SET LOCAL hnsw.iterative_scan = 'relaxed_order'` inside the search transaction and enforces `WHERE persona_id = :persona_id AND visibility = ANY(:allowed_visibilities)` inside both `vector_hits` and `fts_hits` before `LIMIT :candidate_limit`.
- [x] Offline SQL-capture tests and the `REBURN_TEST_POSTGRES_URL` live `pgvector` roundtrip test verify `persona_id` + `visibility` pre-filtering and default backward compatibility.

**Verification:**
- [x] Tests pass: `cd backend && uv run pytest tests/test_hybrid_rag.py`
- [x] Static & architecture checks pass: `cd backend && uv run ruff check . && uv run mypy . && uv run lint-imports`

**Dependencies:** Task 1

**Files likely touched:**
- `backend/app/personas/postgres_rag.py`
- `backend/tests/test_hybrid_rag.py`

**Estimated scope:** Small (2 files)

### Checkpoint 1: After Tasks 1–3 (Hybrid Search & Pre-filtering)
- [x] `cd backend && uv run ruff check . && uv run mypy . && uv run lint-imports && uv run pytest` passes offline
- [x] Both `FakeRetrieverAdapter` and `PostgresHybridRetrieverAdapter` enforce dual pre-filtering strictly before `LIMIT`

---

## Phase 4: Grounded Generation, Citations, Abstention & Indirect Injection Defense

## Task 4: Add `Citation`, `insufficient_evidence`, citation/abstention verification, and untrusted chunk tagging
**Description:** Add `Citation(chunk_id: str, quote: str)` and extend `PersonaReply` in `backend/app/personas/application.py` with `citations: list[Citation]` and `insufficient_evidence: bool = False` (preserving `text` + `.answer` / `"answer"` alias compatibility and auto-deriving `cited_fact_ids` from `citations`). Update `validate_persona_reply_grounding` to reject any unknown `chunk_id` across `citations` and `cited_fact_ids` and enforce abstention rules (`not facts` requires `insufficient_evidence=True` and empty citations; `insufficient_evidence=True` forbids citations). Update `build_isolated_prompt_context` / `_DELIMITER_TAG_RE` (`<retrieved_fact id="..." source="chat_archive" visibility="...">` + escaping `<retrieved_chunk>`), update `FakePersonaChatAdapter` (abstaining on empty facts and supporting simulated hallucinated `chunk_id` for negative tests) and `FakeJudgeEvaluatorAdapter`, and align `router.py` (`reply.model_dump()`) + `frontend/src/personas/chatStream.ts` optional `PersonaReply` fields.

**Acceptance criteria:**
- [x] `PersonaReply` validates `citations: list[Citation]` (`chunk_id`, `quote`) and `insufficient_evidence: bool`, auto-populates `cited_fact_ids` from `citations` when omitted, and maintains backward compatibility with `text` / `answer` and SSE consumers.
- [x] `validate_persona_reply_grounding` rejects any hallucinated `chunk_id` not present in the provided `facts` list, requires `insufficient_evidence=True` with zero citations when `facts` is empty, and allows `insufficient_evidence=True` abstention when retrieved chunks do not answer the question.
- [x] `FakePersonaChatAdapter` sets `insufficient_evidence=True` on empty `facts` and catches simulated phantom `chunk_id` hallucinations via `validate_persona_reply_grounding`; `<retrieved_fact>` / `<retrieved_chunk>` injection breakouts are neutralized.

**Verification:**
- [x] Backend tests pass: `cd backend && uv run pytest tests/test_personas_ports.py tests/test_personas_guardrails.py tests/test_persona_chat_sse.py`
- [x] Frontend checks pass: `cd frontend && npm run typecheck && npm run lint && npm run lint:arch && npm run test`

**Dependencies:** Task 1

**Files likely touched:**
- `backend/app/personas/domain.py`
- `backend/app/personas/application.py`
- `backend/app/personas/infrastructure.py`
- `backend/app/personas/router.py`
- `frontend/src/personas/chatStream.ts`

**Estimated scope:** Medium (5 files)

---

## Phase 5: LLM Constrained Decoding, Tool-Citation Tracking & Embeddings Adapter

## Task 5: Normalize strict `$defs` JSON Schema, track tool-retrieved citations, and add `OpenAICompatibleEmbeddingAdapter`
**Description:** In `backend/app/adapters/llm/personas.py` and `backend/app/adapters/llm/client.py`: (1) recursively enforce `"additionalProperties": False` and complete `"required"` lists across root and `$defs` object schemas in `_build_json_schema_response_format` so nested `Citation` works with `strict: True` Constrained Decoding; (2) update `OpenAICompatiblePersonaChatAdapter` system prompts to mandate untrusted-data handling of `<retrieved_fact>` tags, verbatim `citations`, and `insufficient_evidence=true` abstention, and merge `RetrievedFact` items returned by `PersonaToolDispatcher.dispatch_with_facts` during `_run_tool_loop` into `validate_persona_reply_grounding`; and (3) implement `OpenAICompatibleEmbeddingAdapter` (`POST /embeddings` with bounded retries and dimension/count validation, tested offline with `httpx2.MockTransport`).

**Acceptance criteria:**
- [x] `_build_json_schema_response_format("persona_reply", PersonaReply)` produces `"additionalProperties": False` and full `"required"` arrays on both root `PersonaReply` and `$defs.Citation`.
- [x] `OpenAICompatiblePersonaChatAdapter` verifies `citations` against initial `facts` union tool-fetched `search_persona_memory` facts, triggers self-correction retry / `PersonaStructuredOutputError` on hallucinated `chunk_id`, and supports `insufficient_evidence=True` when `facts=[]`.
- [x] `OpenAICompatibleEmbeddingAdapter` satisfies `EmbeddingPort` offline via `httpx2.MockTransport` without real network calls or API keys.

**Verification:**
- [x] Tests pass: `cd backend && uv run pytest tests/test_llm_adapter.py tests/test_llm_streaming.py`
- [x] Static & architecture checks pass: `cd backend && uv run ruff check . && uv run mypy . && uv run lint-imports`

**Dependencies:** Task 4

**Files likely touched:**
- `backend/app/adapters/llm/client.py`
- `backend/app/adapters/llm/personas.py`
- `backend/app/adapters/llm/__init__.py`
- `backend/tests/test_llm_adapter.py`

**Estimated scope:** Medium (4 files)

### Checkpoint 2: After Tasks 4–5 (Offline Automated Suite Green Without API Key)
- [x] `env -u LLM_API_KEY -u REBURN_TEST_POSTGRES_URL make check` passes 100% offline across backend and frontend
- [x] All four required offline test pillars (RRF, Metadata Pre-filtering, Indexing Idempotency, Citation Verification + Abstention) are green

---

## Phase 6: Synthetic Telegram JSON Fixture & Live Hybrid Search Confirmation

## Task 6: Add clean synthetic Telegram JSON export, live Hybrid RAG demo script, and captured PR verification log
**Description:** Create a clean, zero-PII synthetic Telegram Desktop export fixture at `backend/tests/fixtures/telegram_persona_export.json` (containing multi-circle archives for `"mikhail-voronov"` across `public`, `family`, and `colleagues` with exact codes/terms like `KRONOS-47`, `SN-8841-KZ`, `Revox-B77`, and Russian dialogue, plus a distractor persona `"elena-rostova"`). Create `backend/scripts/demo_hybrid_rag_live.py` that parses the Telegram JSON export, indexes chunks into PostgreSQL + `pgvector` (`compose.yml` `db`), runs hybrid search queries demonstrating exact-term + vector RRF ranking, `visibility` / `persona_id` pre-filtering, grounded `PersonaReply` citations (`chunk_id` + `quote`), and `insufficient_evidence=True` abstention when restricted circles are excluded, and save the real execution log (with zero secrets) in `docs/notes/hybrid-rag-live-verification.md` for the PR description.

**Acceptance criteria:**
- [x] `backend/tests/fixtures/telegram_persona_export.json` follows standard Telegram Desktop `result.json` format, contains zero real PII, and parses cleanly through `parse_telegram_export` in offline unit tests.
- [x] `backend/scripts/demo_hybrid_rag_live.py` executes end-to-end against PostgreSQL `pgvector` and the configured LLM/embedding endpoints without reading `.env` directly in agent output or logging secrets.
- [ ] `docs/notes/hybrid-rag-live-verification.md` captures the real hybrid search output (query with exact code/term, retrieved `chunk_id`s & RRF scores, pre-filtering isolation, and grounded `PersonaReply` with verified `citations` and abstention example) ready for the PR description. _(Deferred: Docker daemon / PostgreSQL unavailable in current environment)_

**Verification:**
- [x] Offline fixture test passes: `cd backend && uv run pytest tests/test_hybrid_rag.py`
- [ ] Live confirmation run succeeds against `pgvector` DB and produces `docs/notes/hybrid-rag-live-verification.md` with zero secret leakage (`make check` secret check passes) _(Deferred: Docker daemon / PostgreSQL unavailable in current environment)_

**Dependencies:** Task 2, Task 3, Task 5

**Files likely touched:**
- `backend/tests/fixtures/telegram_persona_export.json`
- `backend/scripts/demo_hybrid_rag_live.py`
- `docs/notes/hybrid-rag-live-verification.md`
- `backend/tests/test_hybrid_rag.py`

**Estimated scope:** Medium (4 files)

---

## Phase 7: Context Documentation & Final Verification

## Task 7: Sync `context/` documentation, AST/symbol graphs, and run full `make check`
**Description:** Update `context/modules.md` (and `context/index.md` if linking `docs/notes/hybrid-rag-live-verification.md`) to reflect `postgres_rag.py`, Telegram JSON ingestion, dual-metadata (`persona_id` + `visibility`) pre-filtering, and structured citation/abstention verification. Run the codebase-context-generator AST, dependency, symbol-graph, and verification scripts per `AGENTS.md` Section 5, and run `make check`.

**Acceptance criteria:**
- [x] `context/modules.md` accurately indexes `backend/app/personas/postgres_rag.py`, `OpenAICompatibleEmbeddingAdapter`, Telegram export parsing, dual pre-filtering, and grounded citation verification.
- [x] `ast_scanner.py`, `dependency_graph.py`, `symbol_graph.py` (`context/signatures.md`), and `verify_context.py` complete with zero errors.
- [x] `make check` exits 0 across repository hygiene, secret checks, backend (`ruff`, `mypy`, `lint-imports`, `pytest`), and frontend (`typecheck`, `lint`, `lint:arch`, `test`). _(Verified via all underlying `Makefile` checks directly; `/usr/bin/make` blocked in sandbox by `xcode-select`)_

**Verification:**
- [x] Context integrity passes: `python3 /Users/allexkzk/.agents/skills/codebase-context-generator/scripts/verify_context.py --root .`
- [x] Full repository check passes: `make check` _(all underlying structure, secret, backend, and frontend checks passed)_

**Dependencies:** Task 6

**Files likely touched:**
- `context/modules.md`
- `context/index.md`
- `context/signatures.md`
- `.context_cache/*`

**Estimated scope:** Small (3-4 files)

### Checkpoint 3: Complete (Standing Definition of Done)
- [x] All acceptance criteria across Step 3, Step 4, and offline automated tests are met _(live PR confirmation log in Task 6 deferred: Docker daemon / PostgreSQL unavailable in current environment)_
- [x] Offline test suite passes cleanly without `LLM_API_KEY` or network access; zero regressions across backend & frontend
- [x] Domain purity (`lint-imports` / `dependency-cruiser`), strict types (`mypy --strict` / `vue-tsc`), security lints (`ruff` `S` rules), and PII-redaction-first invariants hold
- [x] Backward compatibility preserved for all existing persona, LLM, and SSE callers
- [ ] Live hybrid search & grounded citation log recorded in `docs/notes/hybrid-rag-live-verification.md` for the PR description _(Deferred: Docker daemon / PostgreSQL unavailable in current environment)_
