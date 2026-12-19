# Codebase Context & Navigation

This directory provides structured technical documentation about the **RE:BURN** system architecture, roadmap, planned modules, dependencies, and engineering conventions.

## Navigation Map

1. [Project Plan & MVP Priorities](./project_plan.md) — Core MVP priorities (3D Cemetery & Valuation, Persona Clones, Sealed Wills) and the 5-week roadmap.
2. [System Architecture](./architecture.md) — Modular monolith layout, Mermaid architecture diagram, subsystem boundaries, tech stack, and guardrails.
3. [Module Catalog](./modules.md) — Planned backend/frontend module breakdown and current repository inventory.
4. [Signatures & Symbol Index](./signatures.md) — Extracted function and method signatures (auto-populated via `symbol_graph.py`).
5. [Dependencies & Integrations](./dependencies.md) — Internal dependency graph, planned third-party libraries, and external services.
6. [Engineering Conventions](./conventions.md) — Code style, privacy/AI/security invariants, error handling, and verification strategy.
7. [Archive & Model Distillation Note](../docs/notes/distillation.md) — Pre-RAG archive distillation/noise filtering before `EmbeddingPort` / `pgvector` and post-Week 4 model distillation plan.

## Quick Facts
- **Status**: Active MVP implementation (`backend/app/`, `frontend/src/`) with automated offline checks (`make check`)
- **Primary Languages (Planned)**: Python 3.11+ (FastAPI), TypeScript (Vue 3 + Three.js)
- **Key Entrypoint**: [`Makefile`](../Makefile) (`make check`)
