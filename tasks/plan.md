# Implementation Plan: Cemetery Grid Valuation

## Overview

Extend the first task into a 5 × 5 cemetery grid where a user sets a cell price and sees the recalculated grid. Cover the frontend, backend and PostgreSQL persistence in both the specification and implementation. Preserve unrelated working-tree changes.

## Current state and decisions to resolve

- The existing specification and commit `c65ecef` describe an isolated, pure backend valuation using caller-supplied anchors. The application otherwise has a hello-world Vue frontend and FastAPI backend; Compose defines PostgreSQL, but the application has no persistence layer.
- The user confirmed PostgreSQL is in scope for both specification and implementation, the initial price is $1 per cell, and the existing valuation module must be used.
- Each entered price is at least $1 and sets an anchor with weight equal to the entered amount minus $1 and decay of one cell. Different cells' contributions add; a repeat edit replaces the previous anchor for that cell. Calculated prices can therefore differ from the entered value when other anchors exist.
- The user confirmed a targeted replacement of obsolete code and tests; do not reset history or discard unrelated changes. `AGENTS.md` and `docs/specs/feature-template.md` are pre-existing uncommitted changes.

## Proposed architecture

- Specify one deterministic pricing contract shared by backend tests and observable UI behavior, based on the user's answers. Model the cemetery and its 25 unique coordinate cells, with enough state to reproduce recalculations across restarts.
- Use the existing PostgreSQL service for persistence. Define schema initialization/migration, local configuration and isolated test storage without network or paid calls; ensure grid updates are atomic. Avoid credentials in source or logs.
- Expose a read operation for initial/reloaded grid and the requested POST to update a cell and return the complete updated grid. Validate coordinates and price, and define errors in the specification. Use a development proxy or equivalent existing-convention configuration for frontend requests.
- Render the supplied reference as a responsive, accessible 2D grid; loading, submission and error states must leave the displayed data consistent with the server.

## Tasks

### Task 1: Agree and update the feature specification

**Description:** Resolve the open product questions, document the cross-layer contract and replace the obsolete backend-only scope without removing unrelated changes.

**Acceptance criteria:**
- [x] `docs/specs/01-core-module.md` specifies agreed grid, price influence, persistence scope, API behavior, validation and failure cases with concrete numerical examples.
- [x] The rollback scope and compatibility of existing valuation code are agreed; update this plan and checklist to reflect the final contract.

**Verification:** Review each acceptance case and unresolved question against the user's answers and reference image.

**Dependencies:** User decisions and plan approval. **Estimated scope:** Small, specification and plan files.

### Task 2: Persist and retrieve the initial grid

**Description:** Introduce the minimum persistence and read API for one initial 5 × 5 cemetery with unique cells, using the agreed initial price and initialization policy.

**Acceptance criteria:**
- [x] A fresh installation yields exactly 25 cells with agreed coordinates and initial values; fetching again and restarting preserves state without duplicating cells.
- [x] Storage initialization and the read API handle failures as specified, with isolated tests and no real network calls.

**Verification:** Test initialization, repeated retrieval and persistence; run relevant backend checks. Document setup and schema lifecycle.

**Dependencies:** Task 1. **Estimated scope:** Medium; persistence, API, configuration and focused tests.

### Task 3: Update and recalculate the grid

**Description:** Add the agreed pricing behavior and POST operation; replace or adapt old valuation code only where the new specification requires it.

**Acceptance criteria:**
- [x] A valid cell update returns all 25 persisted current prices and implements the agreed examples, including repeated and multiple edits.
- [x] Invalid coordinates/prices and failed recalculations cannot leave a partial update; other existing behavior remains intact.

**Verification:** Test formula examples, boundaries, multiple edits, persistence and transaction rollback through the HTTP boundary; run backend checks.

**Dependencies:** Tasks 1–2. **Estimated scope:** Medium; domain, API, persistence and focused tests.

### Checkpoint: Backend contract

- [x] Read and update flows work together against isolated test storage; tests and backend checks pass.

### Task 4: Display and edit the grid

**Description:** Replace the hello-world view with the reference-inspired 5 × 5 grid, connect it to the read and update APIs, and support selecting a cell and entering its price.

**Acceptance criteria:**
- [ ] All cell prices render; selecting and submitting a valid price refreshes the grid from the server and visibly reflects neighboring changes.
- [ ] Keyboard interaction, validation, loading and failure states are usable; a reload restores persisted prices.

**Verification:** Test rendering, input, requests and failures with mocked network; run frontend typecheck, lint, tests and build; manually exercise the complete flow at desktop and narrow widths.

**Dependencies:** Tasks 1–3. **Estimated scope:** Medium; frontend view, API integration and tests.

### Task 5: Final integration and repository hygiene

**Description:** Update applicable context and setup documentation, refresh mandated symbol artifacts, and verify the full feature.

**Acceptance criteria:**
- [ ] Agreed acceptance cases pass end to end and context reflects actual modules, data flow and dependencies.
- [ ] `make check`, context generation and verification pass, and an independent review has no actionable findings.

**Verification:** Run the commands prescribed by `AGENTS.md`, inspect the final diff, and perform a restart/persistence smoke test when the local database is available. Report any unavailable verification.

**Dependencies:** Tasks 1–4. **Estimated scope:** Small aside from generated context artifacts.

## Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| Pricing rules are misunderstood | Verify the numerical examples and repeat-edit behavior against the implementation. |
| Partial writes or conflicting edits produce inconsistent grid | Define a transaction boundary and test failed updates; address concurrency within the agreed feature scope. |
| Local PostgreSQL is unavailable | Use isolated test storage where appropriate and report any unverified real-database integration. |
| Existing work is unintentionally lost | Inspect the committed change and preserve unrelated uncommitted files; replace only obsolete feature artifacts. |

## Open questions

None.
