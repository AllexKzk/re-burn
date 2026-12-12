# Agent Instructions & Codebase Guidelines — RE:BURN

Welcome to **RE:BURN**. This file provides essential guidelines, architecture overview, verified commands, and operating constraints for AI agents and automated tools working in this repository.

---

## 1. Project Overview

- **Repository Purpose**: **RE:BURN** is an AI-first SaaS platform for digital memorials, 3D virtual cemetery plots with dynamic valuation, conversational AI persona clones grounded in chat archives, and sealed post-mortem wills.
- **Repository Status**: Hello-world backend and frontend scaffolded; domain features are planned.
- **Planned Languages & Frameworks**:
  - **Backend**: Python 3.11+, FastAPI, Pydantic v2, `uv`, PostgreSQL + `pgvector`
  - **Frontend**: Vue 3 (Composition API), Vite, TypeScript, Pinia, Tailwind CSS, `shadcn-vue` / Radix Vue, Three.js
  - **AI & Observability**: Cloud LLM (OpenAI / Claude / Gemini API) with Structured Outputs & Tool Calling, MCP, Langfuse / OpenTelemetry, `deepeval`
- **Primary Runtime / Environment**: `make`, Docker / Docker Compose (`compose.yml`), Python `uv`, Node.js / `npm`

---

## 2. Essential Commands & Workflow

> [!IMPORTANT]
> Run all commands from the repository root unless explicitly noted.

### Verification & Hygiene (Available Now)

```bash
# Install dependencies
uv sync --project backend
npm ci --prefix frontend

# Run all checks
make check

# Start development servers in separate terminals
cd backend && uv run uvicorn app.main:app --reload
cd frontend && npm run dev
```

### Backend & Frontend Checks (Executed by `make check`)

```bash
# Backend
cd backend && uv run ruff check . && uv run mypy . && uv run lint-imports && uv run pytest

# Frontend
cd frontend && npm run typecheck && npm run lint && npm run lint:arch && npm run test
```

---

## 3. Architecture & Context Navigation

For in-depth architectural details, roadmap, and conventions, refer to the documentation in [`context/`](./context/):

- [**context/index.md**](./context/index.md): Documentation map and quick index.
- [**context/project_plan.md**](./context/project_plan.md): MVP priorities, deliverables, and 5-week mentoring roadmap.
- [**context/architecture.md**](./context/architecture.md): Modular monolith design, dual-stage 3D visualization, tech stack, and guardrails.
- [**context/modules.md**](./context/modules.md): Planned module catalog and current repository file inventory.
- [**context/signatures.md**](./context/signatures.md): Searchable index of extracted function signatures (populated as code is added).
- [**context/dependencies.md**](./context/dependencies.md): Internal dependency graph, third-party stack, and external services.
- [**context/conventions.md**](./context/conventions.md): Code style, privacy/AI/security invariants, and testing strategy.

### Key Entry Points & Hub Modules

| Component / File | Role | Type |
| :--- | :--- | :--- |
| [`Makefile`](./Makefile) | Unified repository verification (`make check`) | Build / Check Entrypoint |
| [`README.md`](./README.md) | Project overview and core feature summary | Documentation Entrypoint |
| [`context/architecture.md`](./context/architecture.md) | Modular monolith boundaries & guardrails | Architecture Spec |
| [`context/project_plan.md`](./context/project_plan.md) | 5-week MVP roadmap & priorities | Roadmap Spec |
| [`docs/adr/0001-architecture-and-ai-boundary.md`](./docs/adr/0001-architecture-and-ai-boundary.md) | Layering & AI contract ports (`/adr`) | Architecture Decision |
| [`docs/security/threat-model.md`](./docs/security/threat-model.md) | OWASP LLM Top 10 & Lethal Trifecta mitigations | Security Spec |

---

## 4. Agent Rules & Operational Constraints

Follow these rules on every task:

1. **Surgical Changes**: Touch only files necessary for the requested feature or fix. Do not reformat adjacent unrelated code.
2. **Never Break Checks**: Always run `make check` before completing a task. Once `backend/` and `frontend/` are scaffolded, ensure `ruff`, `mypy`, `pytest`, `vue-tsc`, `eslint`, and `vitest` pass.
3. **Preserve Domain & Privacy Guardrails**:
   - **Decoupled Domains**: Backend modules (`cemetery`, `personas`, `wills`) must not import each other's internal DB models directly; communicate through service interfaces.
   - **Domain Must Not Import Infrastructure**: Pure domain modules (`app.cemetery.valuation`, `app.*.domain`, and frontend `domain/` modules) must never import infrastructure, database/storage layers, HTTP/UI frameworks, or external LLM/AI SDKs (enforced automatically via `import-linter` and `dependency-cruiser` in `make check`; see [`docs/adr/0001-architecture-and-ai-boundary.md`](./docs/adr/0001-architecture-and-ai-boundary.md)).
   - **PII Redaction First**: Raw chat logs must pass through the PII scrubber before chunking, embedding, or LLM extraction.
   - **Zero-Leakage for Wills**: Never log, serialize, or expose decrypted will payloads, encryption keys, or Dead Man's Switch trigger tokens.
4. **No Speculative Abstractions**: Solve only the immediate problem. Do not add unused configuration or premature abstractions.
5. **Agent Operations & Security Prohibitions**:
   - **No Unverified Packages (Slopsquatting Defense):** Do not autonomously install new dependencies (`uv add`, `pip install`, `npm install`) without verifying the exact package name, necessity, and user approval.
   - **No Secret Exposure:** Never read, log, or commit real `.env` files, private keys, or credentials, and never hardcode secrets in code or tests. Document placeholders in `.env.example` only.
   - **No Unsafe Execution or Deserialization:** Never use `shell=True` in subprocess calls, `eval()` / `exec()`, unsafe deserialization (`pickle`, `yaml.load` without `SafeLoader`), or suppress security findings/errors (`# noqa: S...`, broad `except: pass`) without explicit justification.
   - **No Destructive Commands:** Never run destructive commands such as `git push --force`, `git reset --hard`, `rm -rf`, or database `DROP` / `TRUNCATE` without explicit prior user approval.
   - **No Autonomous PR Merges:** Do not merge PRs with `gh pr merge` without explicit prior user approval.
   - **Offline Tests:** Tests must not make real network requests or paid LLM calls; use mocks or local fixtures.

### Commit Naming

- Name commits `fix(module): short title` or `feature(module): short title`, using the relevant module name and a concise description.

---

## 5. Automatic Context & Graph Maintenance (Post-Change Instruction)

> [!IMPORTANT]
> **Always Keep Context & Symbol Graphs In Sync**:
> If any code is created, modified, or deleted during your task, refresh the symbol graph and context artifacts.

Run the following update sequence:

```bash
# 1. Rescan AST and update symbol/call graphs
python3 /Users/allexkzk/.agents/skills/codebase-context-generator/scripts/ast_scanner.py --root .
python3 /Users/allexkzk/.agents/skills/codebase-context-generator/scripts/dependency_graph.py --manifest .context_cache/ast_manifest.json
python3 /Users/allexkzk/.agents/skills/codebase-context-generator/scripts/symbol_graph.py \
  --manifest .context_cache/ast_manifest.json \
  --save-graph .context_cache/symbol_graph.json \
  --export-signatures context/signatures.md

# 2. Update context documentation if public APIs, modules, or architecture changed:
#    - If new modules were added: update context/modules.md
#    - If architecture/data flow changed: update context/architecture.md
#    - If new dependencies were introduced: update context/dependencies.md

# 3. Verify documentation integrity
python3 /Users/allexkzk/.agents/skills/codebase-context-generator/scripts/verify_context.py --root .
```
