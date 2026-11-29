# Implementation Plan: Cemetery Plot Valuation

## Overview

Implement the isolated backend valuation described in `docs/specs/01-core-module.md`. Deliver the calculation and its tests as one small, verifiable slice; no API, persistence, frontend, fixed anchors, or new dependencies are in scope.

## Architecture decisions

- Keep a typed, deterministic pure function in `backend/app/cemetery/`, using standard-library mathematics and caller-supplied data. The contract and numerical behavior in the spec are authoritative.
- Write tests at the function boundary before the implementation. Verify normal calculations, ordered breakdowns, zero and empty cases, invalid inputs, and non-finite calculated values.
- Refresh the repository's prescribed symbol/context artifacts after code changes, and document the new module's actual status.

## Task 1: Deliver the valuation slice

**Description:** Implement the valuation contract with focused tests and keep the required context documentation current.

**Acceptance criteria:**
- [ ] Valid inputs produce the specified floating-point price and ordered per-anchor distances and contributions; empty anchors and zero weights work as specified.
- [ ] Invalid values and non-finite computed distances or totals raise `ValueError`; no network, persistence, frontend, or cross-domain dependencies are introduced.
- [ ] Required context artifacts describe the new module and all existing and new checks pass.

**Verification:** Demonstrate failing tests before implementation and passing tests afterward; run `make check`, the context generation and verification sequence in `AGENTS.md`, and inspect the diff.

**Dependencies:** None. **Estimated scope:** Medium: module, tests, and required context artifacts.

**Likely files:** `backend/app/cemetery/`, `backend/tests/test_valuation.py`, `context/modules.md`, `context/architecture.md`, `context/signatures.md`, and generated graph artifacts as applicable.

## Checkpoint: Ready for review

- [ ] Task 1 meets its acceptance criteria and the diff contains only relevant feature, test, spec, and required context changes.
- [ ] Independent review reports no actionable findings.

## Risks and mitigations

- Extreme finite numbers can overflow during distance or total calculations: explicitly test and reject non-finite results.
- Exponential decay and floating-point arithmetic are approximate: use tolerance-based assertions and avoid implicit currency rounding.
- Context generation may depend on local tooling: run the prescribed commands and report concrete failures if any.

## Open questions

None blocking: the existing spec sets the scope and behavior. Public Python data shapes may be chosen to implement the specified contract without introducing unnecessary abstractions.
