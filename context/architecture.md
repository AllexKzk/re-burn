# Architecture & Guardrails — RE:BURN

## Current Scaffold

The current implementation consists of a FastAPI hello-world endpoint and a Vue hello-world page. Compose runs these alongside PostgreSQL with pgvector; the applications do not connect to the database yet. The domain layout and integrations below are planned.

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

---

## Tech Stack & Quality Gates

- **Unified Verification:** Run `make check` from the repository root to validate repo hygiene and run backend/frontend checks.
- **Backend (`backend/`):** Python 3.11+, FastAPI, Pydantic v2, `uv`, PostgreSQL + `pgvector` (relational data + vectors + `tsvector`/`pg_trgm` for Hybrid RAG).
  - Target checks: `uv run ruff check .`, `uv run mypy .` (strict mode), `uv run pytest`.
- **Frontend (`frontend/`):** Vue 3 (Composition API), Vite, TypeScript, Pinia, Tailwind CSS, `shadcn-vue` / Radix Vue, Lucide Icons, Three.js.
  - Target checks: `vue-tsc --noEmit`, `eslint`, `vitest`.
- **AI & Observability:** Cloud LLM (OpenAI / Claude / Gemini API) with Structured Outputs & Tool Calling, MCP where needed, Langfuse / OpenTelemetry, `deepeval` / LLM-as-a-Judge.

---

## Privacy, AI & Security Guardrails

- **PII Redaction First:** Raw chat logs (Telegram/WhatsApp) must pass through the PII scrubber (removing phone numbers, passwords, bank details, and third-party identities) *before* chunking, embedding, or LLM extraction.
- **Grounded Personas:** Persona clones must stay grounded in retrieved biographical facts via Hybrid RAG; never fabricate memories or bypass character/jailbreak boundaries.
- **Zero-Leakage for Wills:** Never log, serialize, or expose decrypted will payloads, encryption keys, or Dead Man's Switch trigger tokens.
