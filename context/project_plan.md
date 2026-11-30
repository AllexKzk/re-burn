# Project Plan & MVP Priorities — RE:BURN

## MVP Priorities

1. **3D Cemetery & Valuation (Weeks 1–2 Focus)**
   - **Macro View (3D Planet):** Stylized minimalist dark globe with country selection, cemetery hotspots, and smooth fly-to camera transitions.
   - **Micro View (3D Cemetery Grid):** Local `(x, z)` 3D cemetery with `InstancedMesh` gravestones, proximity aura/heatmap around anchor figures, and interactive plot inspection.
   - **Dynamic Valuation Engine:** Coordinate-based pricing (`base_price + sum(weight * exp(-distance / decay))`) relative to celebrity/historical anchor plots, returning transparent price breakdowns.
2. **Digital Persona Clones (Weeks 3–5 Core AI Focus)**
   - Telegram/WhatsApp archive ingestion, strict PII redaction, Structured Outputs for style/tone extraction, Hybrid RAG, tool calling / MCP, Evals, and production hardening—accessible directly from any gravestone.
3. **Sealed After-Death Wills (Post-Core / Stretch)**
   - Encrypted post-mortem payloads and Dead Man's Switch trigger/verification flow.

---

## 5-Week Mentoring Roadmap (AI-First SaaS Track)

### Week 1 — Skeleton & Setup
- Initialize monorepo (`backend/`, `frontend/`, `compose.yml`) and verification commands (`test`, `lint`, `typecheck`).
- Build core HTTP API skeleton, data models, and PostgreSQL + `pgvector` setup.
- Implement **3D Cemetery & Valuation** MVP: dynamic pricing engine + stylized dark **3D Planet → Cemetery Grid** UI.

### Week 2 — Engineering Quality
- Cover critical API endpoints and the valuation engine with unit and integration tests.
- Run architectural review and security audit (strict input validation, rate limiting, secret isolation).

### Week 3 — LLM API & Hybrid RAG
- Integrate Cloud LLM API with **Structured Outputs (JSON Schema)** to extract persona style, tone, and boundaries from exported chat logs.
- Build ingestion pipeline: **PII redaction** → chunking → embeddings → **Hybrid RAG** (`pgvector` + full-text search + reranking).
- Connect Persona Clone chat drawer to gravestones in the 3D cemetery.

### Week 4 — Agents, MCP & Evals
- Implement multi-step agent loop with **Tool Calling** and **MCP** integration (e.g., querying biographical memory and cemetery plot context).
- Assemble an evaluation dataset (**15–20 test scenarios**) and run **Evals** (deterministic checks + **LLM-as-a-Judge**) to catch prompt and persona regressions.

### Week 5 — Production Readiness
- Add tracing and observability (**Langfuse / OpenTelemetry**).
- Add caching for common queries, token budget limits, and model fallbacks.
- Enforce **prompt injection / jailbreak protection** on persona boundaries and prepare end-to-end demo.
