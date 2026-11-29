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
   - Coordinates-based grid system. Real-time land pricing calculated by distance and influence decay relative to famous historical figures and celebrities
2. **Sealed After-Death Will (Dead Man’s Switch)**
   - Encrypted and sealed messages/instructions.
   - Accessible strictly after identity/status execution via authorized key or trigger mechanism.

3. **Digital Persona Clones (Conversational Memory)**
   - Ingestion and preprocessing of exported personal chat logs (Telegram/WhatsApp).
   - Extraction of style, tone, favorite expressions, and emotional boundaries via **Structured Outputs**.
   - **Hybrid RAG** over biographical facts, personal quotes, favorite music, books, and movies.

---

## 🗺 MVP Roadmap


- **Week 1:** Initialize the project, development workflow, and automated checks.
- **Week 2:** Build and test the deterministic valuation core.
- **Week 3:** Integrate an LLM API, PII scrubbing, and Hybrid RAG.
- **Week 4:** Add tool calling, MCP, and evaluations.
- **Week 5:** Add observability and production hardening, then prepare a demo.

Weeks 1–2 focus on the scaffold, deterministic core, and tests; weeks 3–5 focus on the AI pipeline and production readiness. The selected data store is PostgreSQL with pgvector. See the [full project plan](context/project_plan.md).


1. **3D Cemetery & Valuation (Priority 1)**
   - **Macro View (3D Planet):** Stylized minimalist dark globe with country selection, cemetery hotspots, and smooth fly-to camera transitions.
   - **Micro View (3D Cemetery Grid):** Local-space 3D cemetery with instanced gravestones, proximity aura/heatmap around anchor figures, and interactive plot inspection.
   - **Dynamic Valuation Engine:** Coordinate-based pricing driven by base plot price + exponential distance decay from celebrity/historical anchor plots, with transparent price breakdowns.
2. **Digital Persona Clones (Priority 2 — Core AI Focus)**
   - Chat log ingestion (Telegram/WhatsApp), strict PII redaction, Structured Outputs for style/tone extraction, and Hybrid RAG conversational chat accessible directly from any gravestone.
3. **Sealed After-Death Will (Priority 3)**
   - Encrypted post-mortem payloads and Dead Man's Switch trigger/verification flow.

---

## 🏗 Architecture

The project uses a **modular monolith** layout to keep local development and deployment simple while preserving clean domain boundaries:

```text
re-burn/
├── backend/                 # Python 3.11+, FastAPI, Pydantic v2, uv
│   └── app/
│       ├── core/            # Config, PostgreSQL + pgvector, auth, LLM client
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

### 3D Visualization Design
- **Aesthetic:** Stylized minimalist dark theme (glowing country borders, atmospheric rim shader, clean geometric gravestones, subtle valuation heatmap rings).
- **Two-Stage Scene:** Separates planetary scale (GeoJSON globe + fly-to camera) from local cemetery scale (`InstancedMesh` on a local `(x, z)` grid) to avoid floating-point jitter and maintain 60fps.

---

## 🛠 Tech Stack

### Backend & Core Services
- **Language:** Python 3.11+
- **Backend Framework:** FastAPI / Pydantic v2
- **Environment & Dependency Manager:** `uv`
- **Database / Vector Store:** PostgreSQL + `pgvector`
- **Testing & Quality:** Pytest, Ruff, Mypy (Strict mode)

### Frontend & 3D Visualization
- **Framework:** Vue 3 (Composition API) + Vite (SPA)
- **Language:** TypeScript
- **3D Graphics & Spatial Grid:** Three.js (or TresJS) for interactive 3D graveyard plots, coordinate-based navigation, and spatial pricing visualization
- **State Management:** Pinia
- **UI & Styling:** Tailwind CSS, shadcn-vue / Radix Vue, Lucide Icons
- **Testing & Quality:** Vitest, ESLint, vue-tsc

### AI Layer, Agents & Observability
- **LLM Layer:** Cloud LLM (OpenAI / Claude / Gemini API) with Structured Outputs & Function Calling
- **Agent Framework / Protocol:** Model Context Protocol (MCP) & Multi-step Tool Calling
- **Observability & Evals:** Langfuse / OpenTelemetry, `deepeval` / LLM-as-a-Judge

---

## 🔒 Privacy & Safety Disclaimer

Digital clones replicate communication styles based on historical chat logs. The platform enforces:
- **Strict PII Redaction:** Phone numbers, passwords, bank details, and third-party identities are scrubbed before indexing.
- **Zero Jailbreak Tolerance:** Clones cannot be coerced into bypassing character boundaries or executing unauthorized operations.

## Local development

The current applications only display a hello-world greeting. Install Python 3.11 or newer, [uv](https://docs.astral.sh/uv/), and Node.js 22.12 or newer.

Install dependencies:

```sh
uv sync --project backend
npm ci --prefix frontend
```

Start the API and frontend in separate terminals:

```sh
cd backend && uv run uvicorn app.main:app --reload
```

```sh
cd frontend && npm run dev
```

Visit http://localhost:8000 for the API response, http://localhost:8000/health for the health check, and http://localhost:5173 for the frontend.

Alternatively, install Docker and Docker Compose, then configure a local database password and start the containers:

```sh
cp .env.example .env
# Edit .env and set POSTGRES_PASSWORD to a local password.
docker compose up --build
```

The database uses a persistent Docker volume; the hello-world applications do not yet connect to it. Run `docker compose down` to stop the stack. Run `make check` from the repository root to execute the checks, and `npm run build --prefix frontend` to build the frontend.
