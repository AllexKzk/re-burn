# Dependencies & Ecosystem

## Internal Dependency Graph

AST and dependency analysis (`.context_cache/dependency_graph.json`) currently reports:
- **Total internal edges**: `31`
- **Root Entrypoints**: [`backend/app/main.py`](../backend/app/main.py), [`frontend/src/main.ts`](../frontend/src/main.ts), and [`Makefile`](../Makefile) for verification.
- **Core Hub Modules**: `7` hub modules detected in `.context_cache/dependency_graph.json`.

---

## Third-Party Libraries

The scaffold installs FastAPI, Uvicorn, SQLAlchemy, psycopg, Ruff, mypy, pytest, httpx2, Vue, Vite, TypeScript, vue-tsc, ESLint, Vitest, and jsdom. Remaining feature-specific libraries below are planned.

### Backend (`backend/` — Python 3.11+, managed via `uv`)
| Package / Tool | Purpose | Status |
| :--- | :--- | :--- |
| `fastapi` | HTTP API framework | Installed |
| `sqlalchemy`, `psycopg` | Relational persistence and PostgreSQL driver | Installed |
| `pydantic` (v2) | Data validation & Structured Outputs schemas | Planned |
| `pgvector` / PostgreSQL | Relational storage, vector embeddings, `tsvector`/`pg_trgm` Hybrid RAG | Planned |
| `ruff`, `mypy` | Linting & strict type checking | Planned |
| `pytest`, `pytest-asyncio`, `httpx` | Unit, async service, and in-process API testing | Planned |
| `pytest-cov` | Code coverage reporting on valuation & security rules | Planned |
| `deepeval` | LLM-as-a-Judge evaluation suite | Planned |

### Frontend (`frontend/` — Node.js / `npm`)
| Package / Tool | Purpose | Status |
| :--- | :--- | :--- |
| `vue` (Vue 3 Composition API) | UI framework | Planned |
| `vite`, `typescript`, `pinia` | Build tooling, static typing, state management | Planned |
| `tailwindcss`, `shadcn-vue`, `lucide-vue-next` | Styling, UI primitives, icons | Planned |
| `three` | Dual-stage 3D Planet & Cemetery Grid rendering | Installed |
| `vue-tsc`, `eslint` | Type checking and linting | Planned |
| `vitest`, `@vue/test-utils`, `happy-dom` | Fast unit & component testing with headless DOM | Planned |
| `playwright` | End-to-end browser testing for 3D navigation & chat | Planned |

---

## External Services & Infrastructure
- **PostgreSQL + `pgvector`**: Primary relational, full-text, and vector database (via `compose.yml`).
- **Cloud LLM API**: OpenAI / Claude / Gemini API for Structured Outputs, Tool Calling, and persona chat.
- **MCP (Model Context Protocol)**: Tool integration for biographical memory and cemetery plot context.
- **Langfuse / OpenTelemetry**: Tracing, token budget monitoring, and observability.
