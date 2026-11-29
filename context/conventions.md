# Engineering Conventions & Invariants

## 1. Code Style & Naming
- **Backend (Python 3.11+)**:
  - `snake_case` for files, modules, functions, and variables; `PascalCase` for Pydantic models and classes; `UPPER_SNAKE_CASE` for constants.
  - Enforce formatting and lint rules via `uv run ruff check .` and strict typing via `uv run mypy .`.
- **Frontend (Vue 3 + TypeScript)**:
  - Composition API (`<script setup lang="ts">`) with Pinia stores and modular `src/modules/<domain>/` organization.
  - Enforce types and lint rules via `npm run typecheck` (`vue-tsc --noEmit`) and `npm run lint` (`eslint`).

---

## 2. Error Handling & Security Patterns
- Validate all API inputs strictly with Pydantic v2 schemas.
- Never log, serialize, or expose decrypted will payloads, encryption keys, Dead Man's Switch trigger tokens, or raw unredacted PII.
- Keep `.env` and credential files untracked (enforced by [`.gitignore`](../.gitignore) and `make check`).

---

## 3. Testing Strategy & Skills
- **Unified Gate**: Run `make check` from the repository root to verify required files, ensure `.env` is not tracked, and run backend/frontend suites when present.
- **Backend Testing (`pytest`)**:
  - `pytest` & `pytest-asyncio`: Async test execution for FastAPI endpoints and services.
  - `httpx.AsyncClient`: Fast in-process HTTP client tests without external network sockets.
  - `pytest-cov`: Strict branch coverage enforcement on core modules (`cemetery` valuation math, PII scrubber, will encryption).
  - TDD principle: Write reproducing or boundary tests before implementing new domain logic.
- **Frontend Testing (`vitest` & `@vue/test-utils`)**:
  - `vitest`: Vite-native runner for fast unit and component tests.
  - `@vue/test-utils` + `happy-dom`: Test Vue 3 components, props/emits, and Pinia stores in a lightweight headless DOM.
  - Three.js isolation: Test spatial coordinate math, distance decay pricing calculations, and data transforms as pure functions; mock WebGL contexts for visual scene components.
  - `playwright`: End-to-end integration tests for critical user journeys (3D cemetery fly-to camera, plot inspection, persona chat drawer).
- **AI & RAG Evals (`deepeval`)**:
  - 15–20 benchmark scenario dataset.
  - Deterministic checks (exact PII scrub, schema validation) + LLM-as-a-Judge (persona tone consistency, grounding, zero jailbreak tolerance).

---

## 4. Critical Invariants (Do Not Break)
- **Decoupled Domains**: Backend modules (`cemetery`, `personas`, `wills`) must not import each other's internal DB models directly; communicate through service interfaces.
- **Two-Stage 3D Scene (`cemetery3d`)**: Keep the Macro Planet (GeoJSON globe + fly-to camera) separate from the Micro Cemetery (`InstancedMesh` on a local `(x, z)` grid) to avoid `float32` precision jitter and maintain 60fps.
- **PII Redaction First**: Raw Telegram/WhatsApp chat logs must pass through the PII scrubber (removing phone numbers, passwords, bank details, and third-party identities) *before* chunking, embedding, or LLM extraction.
- **Grounded Personas**: Persona clones must stay grounded in retrieved biographical facts via Hybrid RAG; never fabricate memories or bypass character/jailbreak boundaries.
- **Zero-Leakage for Wills**: Never log, serialize, or expose decrypted will payloads, encryption keys, or Dead Man's Switch trigger tokens.
