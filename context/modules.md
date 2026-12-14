# Module Catalog

This document indexes the current repository files and the planned modular monolith structure defined in [System Architecture](./architecture.md).

> [!NOTE]
> The backend contains the `cemetery`, `personas`, `core`, and `adapters/llm` modules alongside the FastAPI entrypoint, and the frontend includes `personas/chatStream.ts` and `PersonaChatDrawer.vue`. The `wills` and 3D `cemetery3d` modules remain planned.

## Current Repository Inventory

| Path | Kind | Purpose |
| :--- | :--- | :--- |
| [`backend/app/main.py`](../backend/app/main.py) | Backend | FastAPI entrypoint, health, cemetery grid, and mounted persona router |
| [`backend/app/core/config.py`](../backend/app/core/config.py) | Backend | Runtime settings and LLM configuration |
| [`backend/app/cemetery/valuation.py`](../backend/app/cemetery/valuation.py) | Backend | Pure cemetery plot valuation and per-anchor breakdown |
| [`backend/app/cemetery/storage.py`](../backend/app/cemetery/storage.py) | Backend | Persistent cemetery and plot initialization, retrieval and atomic recalculation |
| [`backend/app/personas/domain.py`](../backend/app/personas/domain.py) | Backend | Persona domain models, tool allowlist, argument schemas, and output truncation |
| [`backend/app/personas/application.py`](../backend/app/personas/application.py) | Backend | Persona ports (`PersonaMemoryPort`, `PersonaReactionsPort`, `PersonaChatPort`) and `PersonaToolDispatcher` |
| [`backend/app/personas/infrastructure.py`](../backend/app/personas/infrastructure.py) | Backend | Deterministic in-memory persona memory and reactions stores |
| [`backend/app/personas/router.py`](../backend/app/personas/router.py) | Backend | FastAPI SSE streaming endpoint (`POST /personas/{persona_id}/chat/stream`) |
| [`backend/app/adapters/llm/client.py`](../backend/app/adapters/llm/client.py) | Backend | OpenAI-compatible HTTP LLM client with tool-calling support and secret redaction |
| [`backend/app/adapters/llm/personas.py`](../backend/app/adapters/llm/personas.py) | Backend | `OpenAICompatiblePersonaChatAdapter` with bounded `max_tool_rounds` loop |
| [`frontend/src/App.vue`](../frontend/src/App.vue) | Frontend | Main Vue application view integrating the cemetery grid and Persona Chat drawer |
| [`frontend/src/core/config.ts`](../frontend/src/core/config.ts) | Frontend | Frontend runtime configuration and API base URL |
| [`frontend/src/personas/chatStream.ts`](../frontend/src/personas/chatStream.ts) | Frontend | Typed SSE stream consumer for persona chat |
| [`frontend/src/components/PersonaChatDrawer.vue`](../frontend/src/components/PersonaChatDrawer.vue) | Frontend | Persona chat drawer UI showing streaming status, tool calls, and replies |
| [`compose.yml`](../compose.yml) | Infrastructure | Local frontend, backend, and PostgreSQL services |
| [`AGENTS.md`](../AGENTS.md) | Config / Docs | Primary AI agent instructions, verified commands, and rules |
| [`Makefile`](../Makefile) | Build / Check | Runs `make check` for repo structure, secret checks, and conditional backend/frontend checks |
| [`README.md`](../README.md) | Documentation | High-level product overview and feature summary |
| [`.gitignore`](../.gitignore) | Git Config | Ignores `.env*`, keys, Python caches, Node artifacts, and OS files |
| [`docs/assets/plot-valuation-grid.png`](../docs/assets/plot-valuation-grid.png) | Asset | Diagram illustrating dynamic land plot valuation grid |

---

## Backend Modules (`backend/app/`)

### Module: `core` (`backend/app/core/`)
- **Overview**: Shared configuration, environment settings, and planned database/auth primitives.
- **Status**: `config.py` implemented; PostgreSQL + `pgvector` and authentication remain planned.

### Module: `adapters/llm` (`backend/app/adapters/llm/`)
- **Overview**: OpenAI-compatible LLM transport client (`client.py`) and bounded tool-calling persona chat adapter (`personas.py`).
- **Status**: Implemented with offline `MockTransport` test coverage.

### Module: `cemetery` (`backend/app/cemetery/`)
- **Overview**: Spatial `(x, z)` grid management, celebrity/historical anchor figures, and dynamic valuation engine (`base_price + sum(weight * exp(-distance / decay))`).
- **Status**: Valuation calculation, anchor storage and persistent 5 × 5 grid reads and updates implemented.

### Module: `personas` (`backend/app/personas/`)
- **Overview**: Persona domain models, tool allowlist and strict Pydantic schemas (`domain.py`), ports and `PersonaToolDispatcher` (`application.py`), in-memory stores (`infrastructure.py`), and SSE chat streaming endpoint (`router.py`). Chat archive parsers, PII scrubber, and Hybrid RAG remain planned.
- **Status**: Tool security foundation, bounded tool-calling ports, and SSE router implemented.

### Module: `wills` (`backend/app/wills/`)
- **Overview**: Encrypted post-mortem will payloads and Dead Man's Switch state machine.
- **Status**: Planned (Stretch / Post-Core).

---

## Planned Frontend Modules (`frontend/src/modules/`)

### Module: `cemetery3d` (`frontend/src/modules/cemetery3d/`)
- **Overview**: Dual-stage Three.js visualization separating the Macro Planet (GeoJSON globe + fly-to camera) from the Micro Cemetery (`InstancedMesh` gravestones on a local `(x, z)` grid).
- **Status**: Planned (Week 1–2 MVP focus).

### Module: `persona` (`frontend/src/personas/`, `frontend/src/components/PersonaChatDrawer.vue`)
- **Overview**: Typed SSE stream consumer (`chatStream.ts`) and gravestone-linked clone chat drawer (`PersonaChatDrawer.vue`). Chat archive upload flow and trait preview remain planned.
- **Status**: SSE chat client and drawer UI implemented.

### Module: `wills` (`frontend/src/modules/wills/`)
- **Overview**: Will composer, encryption key setup, and Dead Man's Switch check-in UI.
- **Status**: Planned (Stretch / Post-Core).
