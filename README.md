# RE:BURN 🪦🔥

> **AI-Powered Digital Memorials & Virtual Cemetery Service**  
> *Preserving human identity, personal history, and last wills through grounded conversational AI clones.*

---

## 📌 Overview

**RE:BURN** is an AI-first SaaS platform that lets people create digital memorials with interactive AI clones of themselves based on their communication archives (Telegram/WhatsApp), purchase virtual graveyard plots, and store tamper-proof, sealed post-mortem wills.

**Course track:** Track 1 — AI-First SaaS.

Personal memories and conversations are scattered across archives and can be lost or become difficult for loved ones to revisit. RE:BURN aims to bring them together in a digital memorial, with privacy-conscious tools for preserving personal stories and final wishes.

---

## 🚀 Core Features

1. **Dynamic Land Plot Valuation Engine**
   - Coordinates-based grid system. Real-time land pricing calculated by distance and influence decay relative to famous historical figures and celebrities.

   <p align="center">
     <img src="docs/assets/plot-valuation-grid.png" alt="Dynamic Land Plot Valuation Grid" width="420" />
   </p>
2. **Sealed After-Death Will (Dead Man’s Switch)**
   - Encrypted and sealed messages/instructions.
   - Accessible strictly after identity/status execution via authorized key or trigger mechanism.

3. **Digital Persona Clones (Conversational Memory)**
   - Ingestion and preprocessing of exported personal chat logs (Telegram/WhatsApp).
   - Extraction of style, tone, favorite expressions, and emotional boundaries via **Structured Outputs**.
   - **Hybrid RAG** over biographical facts, personal quotes, favorite music, books, and movies.

---

## 📚 Documentation & Context

### Five-week roadmap

- **Week 1:** Initialize the project, development workflow, and automated checks.
- **Week 2:** Build and test the deterministic valuation core.
- **Week 3:** Integrate an LLM API, PII scrubbing, and Hybrid RAG.
- **Week 4:** Add tool calling, MCP, and evaluations.
- **Week 5:** Add observability and production hardening, then prepare a demo.

Weeks 1–2 focus on the scaffold, deterministic core, and tests; weeks 3–5 focus on the AI pipeline and production readiness. The selected data store is PostgreSQL with pgvector. See the [full project plan](context/project_plan.md).

Detailed roadmap, architecture, tech stack, and guardrails are documented in the `context/` directory:

- 📋 **[Project Plan & MVP Priorities](context/project_plan.md)** — Core MVP priorities, deliverables (3D Cemetery & Valuation, Persona Clones, Post-Mortem Wills), and the 5-week development roadmap.
- 🏗 **[Architecture, Tech Stack & Guardrails](context/architecture.md)** — Modular monolith design, dual-stage 3D visualization (Planet → Cemetery Grid), technology choices, and strict privacy & security guardrails.

## Local development

Install Python 3.11 or newer, [uv](https://docs.astral.sh/uv/), Node.js 22.12 or newer, and PostgreSQL.

Install dependencies:

```sh
uv sync --project backend
npm ci --prefix frontend
```

Start the API and frontend in separate terminals:

```sh
# Set PostgreSQL connection variables PGHOST, PGUSER, PGDATABASE and PGPASSWORD
# for your local database before starting the API.
cd backend && uv run uvicorn app.main:app --reload --port 8100
```

```sh
cd frontend && npm run dev
```

Visit http://localhost:8100 for the API response, http://localhost:8100/health for the health check, and http://localhost:5173 for the frontend.

Alternatively, install Docker and Docker Compose, then configure a local database password and start the containers:

```sh
cp .env.example .env
# Edit .env and set POSTGRES_PASSWORD to a local password.
docker compose up --build
```

The database uses a persistent Docker volume. The first request to `GET /cemetery` creates the cemetery tables and initializes missing plots; subsequent requests preserve existing prices. The schema is initialized automatically and is not yet managed by migrations. Run `docker compose down` to stop the stack. Run `make check` from the repository root to execute the checks, and `npm run build --prefix frontend` to build the frontend.
