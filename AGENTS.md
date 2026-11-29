# AGENTS.md — RE:BURN

**RE:BURN** is an AI-first SaaS platform for digital memorials, 3D virtual cemetery plots with dynamic valuation, conversational AI persona clones grounded in chat archives, and sealed post-mortem wills.

## Project Context

- **MVP Priorities & Roadmap:** [context/project_plan.md](context/project_plan.md)
- **Architecture, Tech Stack & Guardrails:** [context/architecture.md](context/architecture.md)

## Commands

Run from the repository root:

```sh
uv sync --project backend
npm ci --prefix frontend
make check
cd backend && uv run uvicorn app.main:app --reload
# In a separate terminal:
cd frontend && npm run dev
# Backend tests:
cd backend && uv run pytest
# Frontend tests:
cd frontend && npm run test
```

## Agent restrictions

- Do not read or commit real `.env` files, private keys, or credentials.
- Do not run destructive commands such as `git push --force`, `git reset --hard`, or `rm -rf`, or merge PRs with `gh pr merge`, without prior user approval.
- Tests must not make real network requests or paid LLM calls; use mocks or local fixtures.
