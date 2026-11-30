# Module Catalog

This document indexes the current repository files and the planned modular monolith structure defined in [System Architecture](./architecture.md).

> [!NOTE]
> The backend contains a cemetery valuation module alongside the hello-world scaffold. Other domain modules remain planned.

## Current Repository Inventory

| Path | Kind | Purpose |
| :--- | :--- | :--- |
| [`backend/app/main.py`](../backend/app/main.py) | Backend | FastAPI hello-world, health and cemetery grid endpoints |
| [`backend/app/cemetery/valuation.py`](../backend/app/cemetery/valuation.py) | Backend | Pure cemetery plot valuation and per-anchor breakdown |
| [`backend/app/cemetery/storage.py`](../backend/app/cemetery/storage.py) | Backend | Persistent cemetery and plot initialization, retrieval and atomic recalculation |
| [`frontend/src/App.vue`](../frontend/src/App.vue) | Frontend | Vue hello-world view |
| [`compose.yml`](../compose.yml) | Infrastructure | Local frontend, backend, and PostgreSQL services |
| [`AGENTS.md`](../AGENTS.md) | Config / Docs | Primary AI agent instructions, verified commands, and rules |
| [`Makefile`](../Makefile) | Build / Check | Runs `make check` for repo structure, secret checks, and conditional backend/frontend checks |
| [`README.md`](../README.md) | Documentation | High-level product overview and feature summary |
| [`.gitignore`](../.gitignore) | Git Config | Ignores `.env*`, keys, Python caches, Node artifacts, and OS files |
| [`docs/assets/plot-valuation-grid.png`](../docs/assets/plot-valuation-grid.png) | Asset | Diagram illustrating dynamic land plot valuation grid |

---

## Backend Modules (`backend/app/`)

### Module: `core` (`backend/app/core/`)
- **Overview**: Shared configuration, PostgreSQL + `pgvector` database setup, authentication, encryption primitives, and Cloud LLM client.
- **Status**: Planned (not yet scaffolded).

### Module: `cemetery` (`backend/app/cemetery/`)
- **Overview**: Spatial `(x, z)` grid management, celebrity/historical anchor figures, and dynamic valuation engine (`base_price + sum(weight * exp(-distance / decay))`).
- **Status**: Valuation calculation, anchor storage and persistent 5 × 5 grid reads and updates implemented.

### Module: `personas` (`backend/app/personas/`)
- **Overview**: Telegram/WhatsApp chat archive parsers, strict PII scrubber, Structured Outputs style/tone extraction, Hybrid RAG (`pgvector` + `tsvector`/`pg_trgm`), and conversational clone API.
- **Status**: Planned (Week 3–5 Core AI focus).

### Module: `wills` (`backend/app/wills/`)
- **Overview**: Encrypted post-mortem will payloads and Dead Man's Switch state machine.
- **Status**: Planned (Stretch / Post-Core).

---

## Planned Frontend Modules (`frontend/src/modules/`)

### Module: `cemetery3d` (`frontend/src/modules/cemetery3d/`)
- **Overview**: Dual-stage Three.js visualization separating the Macro Planet (GeoJSON globe + fly-to camera) from the Micro Cemetery (`InstancedMesh` gravestones on a local `(x, z)` grid).
- **Status**: Planned (Week 1–2 MVP focus).

### Module: `persona` (`frontend/src/modules/persona/`)
- **Overview**: Chat archive upload flow, extracted trait preview, and gravestone-linked clone chat drawer.
- **Status**: Planned (Week 3–5 Core AI focus).

### Module: `wills` (`frontend/src/modules/wills/`)
- **Overview**: Will composer, encryption key setup, and Dead Man's Switch check-in UI.
- **Status**: Planned (Stretch / Post-Core).
