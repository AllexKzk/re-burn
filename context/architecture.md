# Architecture & Guardrails — RE:BURN

## Current Scaffold

The current implementation provides a FastAPI cemetery grid API backed by PostgreSQL and the pure cemetery valuation function, alongside a Vue hello-world page. Grid updates save each submitted price and recalculate all plot prices atomically. Compose runs the applications with PostgreSQL and pgvector. The remaining domain layout and integrations below are planned.

## Architecture & Module Boundaries

The project follows a **modular monolith** layout:

```text
re-burn/
├── backend/                 # Python 3.11+, FastAPI, Pydantic v2, uv
│   └── app/
│       ├── core/            # Config, PostgreSQL + pgvector, auth, encryption, LLM client
│       ├── cemetery/        # Spatial grid, anchor figures, dynamic valuation engine
│       ├── personas/        # Chat parsers (TG/WA), PII scrubber, Hybrid RAG, chat API
│       └── wills/           # Encrypted payloads, Dead Man's Switch state machine
├── frontend/                # Vue 3 (Composition API), Vite, TypeScript, Pinia
│   └── src/
│       └── modules/
│           ├── cemetery3d/  # Three.js dual-stage scene (Planet -> Cemetery Grid)
│           ├── persona/     # Archive upload, trait preview, clone chat drawer
│           └── wills/       # Will composer, key setup, check-in UI
└── compose.yml              # PostgreSQL (+ pgvector), observability & local services
```

### Domain & 3D Rules
- **Decoupled Domains:** Backend modules (`cemetery`, `personas`, `wills`) must not import each other's internal DB models directly; communicate through service interfaces.
- **Two-Stage 3D Scene (`cemetery3d`):** Keep the Macro Planet (GeoJSON globe + fly-to camera) separate from the Micro Cemetery (`InstancedMesh` on a local `(x, z)` grid) to avoid `float32` precision jitter and maintain 60fps.
- **Visual Style:** Stylized minimalist dark aesthetic (glowing country borders, atmospheric rim shader, clean geometric gravestones, subtle valuation heatmap rings).

```mermaid
graph TD
    Client["Vue 3 + Three.js Frontend (cemetery3d, persona, wills)"] --> API["FastAPI Modular Monolith"]
    API --> Cemetery["cemetery (Grid & Valuation)"]
    API --> Personas["personas (PII Scrubber & Hybrid RAG)"]
    API --> Wills["wills (Encrypted Payloads & Switch)"]
    Cemetery --> DB["PostgreSQL + pgvector"]
    Personas --> DB
    Personas --> LLM["Cloud LLM + MCP + Langfuse"]
    Wills --> DB
```

---

## Tech Stack & Quality Gates

- **Unified Verification:** Run `make check` from the repository root to validate repo hygiene and run backend/frontend checks.
- **Infrastructure & Containers:** Docker, Docker Compose (`compose.yml` orchestrating PostgreSQL + `pgvector`, local services, and multi-stage container builds).
- **Backend (`backend/`):** Python 3.11+, FastAPI, Pydantic v2, `uv`, PostgreSQL + `pgvector` (relational data + vectors + `tsvector`/`pg_trgm` for Hybrid RAG).
  - Target checks: `uv run ruff check .`, `uv run mypy .` (strict mode), `uv run pytest`.
  - Testing stack: `pytest` and `pytest-asyncio` for unit and async tests, `httpx.AsyncClient` for in-process API tests, and `pytest-cov` to track coverage of critical logic. Prioritize valuation boundaries, PII redaction, and will encryption behavior.
- **Frontend (`frontend/`):** Vue 3 (Composition API), Vite, TypeScript, Pinia, Tailwind CSS, `shadcn-vue` / Radix Vue, Lucide Icons, Three.js.
  - Target checks: `vue-tsc --noEmit`, `eslint`, `vitest`.
  - Testing stack: `vitest` with `@vue/test-utils` and `happy-dom` for component, store, and unit tests; use Playwright for critical end-to-end user journeys. Keep Three.js calculations testable as pure functions and mock WebGL for scene-component tests.
- **AI & Observability:** Cloud LLM (OpenAI / Claude / Gemini API) with Structured Outputs & Tool Calling, MCP where needed, Langfuse / OpenTelemetry, `deepeval` / LLM-as-a-Judge.

---

## Privacy, AI & Security Guardrails

- **PII Redaction First:** Raw chat logs (Telegram/WhatsApp) must pass through the PII scrubber (removing phone numbers, passwords, bank details, and third-party identities) *before* chunking, embedding, or LLM extraction.
- **Grounded Personas:** Persona clones must stay grounded in retrieved biographical facts via Hybrid RAG; never fabricate memories or bypass character/jailbreak boundaries.
- **Zero-Leakage for Wills:** Never log, serialize, or expose decrypted will payloads, encryption keys, or Dead Man's Switch trigger tokens.
