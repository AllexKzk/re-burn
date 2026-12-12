# Implementation Plan: 3D Minimalist Pastel Cemetery Planet (`cemetery3d`)

## Overview

Build the Stage 1 macro **3D Planet** view for **RE:BURN** (`frontend/src/cemetery3d/`) on a dedicated feature branch. The planet uses a minimalist, low-poly, pastel aesthetic inspired by the reference image (faceted turquoise/teal sphere, soft pastel coral/cream accents, subtle orbital ring, dark starry backdrop) with no detailed continent or terrain geometry at a distance. Cemetery locations across 7 major cities/regions (**New York, Miami, Moscow, Berlin, France [Paris], Tokyo, Pekin [Beijing]**) are plotted on the 3D sphere and dynamically group into clusters when zoomed out, splitting into individual cemetery markers as the user zooms in.

---

## Architecture Decisions

1. **Branch Strategy**:
   - `main` currently points only to `Initial commit`, while all scaffolding (`frontend/`, `backend/`, `Makefile`, `AGENTS.md`, `.dependency-cruiser.mjs`) lives on `feature/architecture-security`.
   - Create the new feature branch `feature/frontend-3d-planet` from `feature/architecture-security` (unless `feature/architecture-security` is merged to `main` first).
2. **Clean Layering & `.dependency-cruiser.mjs` Compliance**:
   - `frontend/src/cemetery3d/domain/`: Pure TypeScript types, spherical coordinate math (`latLonToCartesian`, `angularDistance`), zoom-level angular clustering (`clusterCemeteries`), and static seed data for the 7 cities. **Zero** imports from `three`, `vue`, `infrastructure/`, `adapters/`, or `components/`.
   - `frontend/src/cemetery3d/application/`: Pure view-state & camera target selection logic (depends only on `domain/`).
   - `frontend/src/cemetery3d/infrastructure/`: Three.js WebGL renderer, low-poly pastel planet mesh (`IcosahedronGeometry` + `flatShading`), starfield, orbital ring, `OrbitControls`, raycasting/screen-projection, and `dispose()` lifecycle management.
   - `frontend/src/cemetery3d/components/`: `PlanetView.vue` (canvas host + minimalist pastel HUD overlay for cluster badges, city/cemetery tooltips, and selected-cemetery card).
3. **Minimalist Pastel Visuals (No Detailed Continents)**:
   - Use a low-poly faceted `IcosahedronGeometry` (detail 2 or 3) with `MeshStandardMaterial({ flatShading: true })` in pastel turquoise/teal (`#38b2ac` / `#4fd1c5`), lit by soft warm/cool directional + hemisphere lights against a deep starry space background (`#0b1116`), plus a thin pastel cream orbital ring (`#f3e8dc`). No GeoJSON borders or terrain heightmaps.
4. **Zoom-Based Clustering**:
   - Seed 2–3 cemetery sites per city (e.g., 15–18 sites total across the 7 cities) so clustering is meaningful at both regional zoom (e.g., NY+Miami, Berlin+Paris, Tokyo+Beijing) and city zoom.
   - Recompute clusters purely in `domain/clustering.ts` from camera distance -> angular threshold. Render markers/clusters as crisp HTML/SVG overlay badges projected from 3D surface positions (with back-face / horizon culling) or Three.js sprites, avoiding blurry WebGL text.
5. **Coexistence with Existing 2D Cemetery Grid**:
   - Keep the existing 2D 5×5 valuation grid in `App.vue` functional (e.g., via a minimal header mode switch `3D Planet` / `Plot Grid`) and ensure existing `tests/App.test.ts` continues to pass without breaking Stage 1 navigation.

---

## Dependencies Requiring User Approval

Per `AGENTS.md` Section 4.5 (*No Unverified Packages*), the following npm packages are required and must be approved before running `npm install`:
- `three` (runtime 3D WebGL library)
- `@types/three` (devDependency for TypeScript types)

---

## Task List

### Phase 1: Branch Setup & Dependencies
- [ ] **Task 1**: Create feature branch `feature/frontend-3d-planet` from `feature/architecture-security` and verify baseline `make check`.
  - **Acceptance criteria**: Branch `feature/frontend-3d-planet` is checked out; baseline frontend/backend checks pass.
  - **Verification**: `git branch --show-current` outputs `feature/frontend-3d-planet`; `cd frontend && npm run typecheck && npm run lint && npm run lint:arch && npm run test` passes.
  - **Dependencies**: Decision on base branch (`feature/architecture-security` vs `main`).
  - **Scope**: XS (git only).

- [ ] **Task 2**: Install `three` and `@types/three` in `frontend/` (after user approval).
  - **Acceptance criteria**: `three` is in `frontend/package.json` `dependencies`; `@types/three` is in `devDependencies`; `package-lock.json` is updated; `npm run typecheck` passes.
  - **Verification**: `cd frontend && npm run typecheck && npm run lint:arch`.
  - **Dependencies**: Task 1, user approval for `three` and `@types/three`.
  - **Scope**: S (2 files: `frontend/package.json`, `frontend/package-lock.json`).

### Checkpoint: Foundation Ready
- [ ] Feature branch active, `three` installed, all baseline checks pass.

---

### Phase 2: Pure Domain Layer (`cemetery3d/domain/`)
- [ ] **Task 3**: Define domain types and spherical coordinate math (`types.ts`, `coordinates.ts`).
  - **Acceptance criteria**:
    - `GeoPoint`, `CemeterySite`, `PlanetCluster`, and `Vec3` types defined.
    - `latLonToCartesian(lat, lon, radius)` and `angularDistance(a, b)` implemented as pure functions with no external imports.
    - Unit tests verify poles, equator, prime meridian, and antipodal angular distances.
  - **Verification**: `cd frontend && npm run test -- coordinates` and `npm run lint:arch`.
  - **Dependencies**: Task 1.
  - **Files likely touched**: `frontend/src/cemetery3d/domain/types.ts`, `frontend/src/cemetery3d/domain/coordinates.ts`, `frontend/tests/cemetery3d/coordinates.test.ts`.
  - **Scope**: S (3 files).

- [ ] **Task 4**: Implement zoom-based angular clustering and 7-city dataset (`clustering.ts`, `cities.ts`).
  - **Acceptance criteria**:
    - Dataset includes **NY, Miami, Moscow, Berlin, France (Paris), Tokyo, Pekin (Beijing)** with accurate coordinates and 2–3 cemetery sites per city.
    - `zoomDistanceToThreshold(distance, minDist, maxDist)` maps camera distance monotonically to an angular clustering threshold.
    - `clusterCemeteries(sites, thresholdRad)` deterministically groups nearby sites into `PlanetCluster` objects (with centroid, count, and member sites) and splits them when threshold shrinks.
    - Unit tests verify clustering at far, medium, and close zoom levels.
  - **Verification**: `cd frontend && npm run test -- clustering` and `npm run lint:arch`.
  - **Dependencies**: Task 3.
  - **Files likely touched**: `frontend/src/cemetery3d/domain/cities.ts`, `frontend/src/cemetery3d/domain/clustering.ts`, `frontend/tests/cemetery3d/clustering.test.ts`.
  - **Scope**: M (3 files).

### Checkpoint: Domain & Clustering Verified
- [ ] `npm run lint:arch` confirms zero dependency violations in `domain/`.
- [ ] All domain unit tests pass (`coordinates.test.ts`, `clustering.test.ts`).

---

### Phase 3: Three.js Scene Adapter (`cemetery3d/infrastructure/`) & Application State
- [ ] **Task 5**: Implement `application/planetState.ts` for selection, hover, and fly-to target state.
  - **Acceptance criteria**:
    - Pure TypeScript state helpers for selecting a cluster (computes zoom-in target) vs selecting a single cemetery (opens detail card) vs resetting view.
    - Zero imports from `infrastructure/` or `three` (verified by `depcruise`).
  - **Verification**: `cd frontend && npm run test -- planetState` and `npm run lint:arch`.
  - **Dependencies**: Task 4.
  - **Files likely touched**: `frontend/src/cemetery3d/application/planetState.ts`, `frontend/tests/cemetery3d/planetState.test.ts`.
  - **Scope**: S (2 files).

- [ ] **Task 6**: Build the Three.js pastel low-poly planet scene (`infrastructure/planetScene.ts`).
  - **Acceptance criteria**:
    - Renders a low-poly faceted pastel globe (`IcosahedronGeometry` with `flatShading: true`), subtle pastel orbital ring, soft lighting, and dark starry background.
    - Configures `OrbitControls` with damping, min/max zoom distances, and smooth camera fly-to transitions.
    - Projects 3D cluster/cemetery positions to 2D screen coordinates with horizon/back-face visibility flags on camera/frame updates.
    - Cleanly disposes geometries, materials, controls, and renderer on teardown; unit-tested with mocked WebGL/Three bindings.
  - **Verification**: `cd frontend && npm run typecheck && npm run lint && npm run test -- planetScene`.
  - **Dependencies**: Task 2, Task 3.
  - **Files likely touched**: `frontend/src/cemetery3d/infrastructure/planetScene.ts`, `frontend/tests/cemetery3d/planetScene.test.ts`.
  - **Scope**: S (2 files).

### Checkpoint: 3D Engine Ready
- [ ] Scene builds, typechecks, lints, and passes unit tests with mocked WebGL.

---

### Phase 4: Vue UI Integration & Verification
- [ ] **Task 7**: Create `PlanetView.vue` component with pastel HUD, cluster badges, and cemetery preview card.
  - **Acceptance criteria**:
    - Mounts `planetScene` in a full-viewport or framed dark-space container with resize handling and unmount cleanup.
    - Renders visible cluster badges (with count) and individual cemetery pins (pastel coral/mint accents); clicking a cluster zooms in, clicking a cemetery opens a minimal info card ("Детализация кладбища — следующий этап").
    - Includes quick-jump city pills (NY, Miami, Moscow, Berlin, Paris, Tokyo, Beijing) for effortless navigation.
  - **Verification**: `cd frontend && npm run typecheck && npm run lint && npm run test -- PlanetView`.
  - **Dependencies**: Task 5, Task 6.
  - **Files likely touched**: `frontend/src/cemetery3d/components/PlanetView.vue`, `frontend/tests/cemetery3d/PlanetView.test.ts`.
  - **Scope**: S (2 files).

- [ ] **Task 8**: Integrate `PlanetView.vue` into `App.vue` and run full `make check` + context sync.
  - **Acceptance criteria**:
    - `App.vue` provides clean access to `PlanetView` (and preserves existing 2D plot grid functionality / tests).
    - `make check` (`ruff`, `mypy`, `lint-imports`, `pytest`, `vue-tsc`, `eslint`, `depcruise`, `vitest`) passes completely.
    - `frontend/npm run build` succeeds.
    - Context & symbol graphs updated per `AGENTS.md` Section 5 (`ast_scanner.py`, `dependency_graph.py`, `symbol_graph.py`, `verify_context.py`).
  - **Verification**: `make check`, `cd frontend && npm run build`, `python3 /Users/allexkzk/.agents/skills/codebase-context-generator/scripts/verify_context.py --root .`.
  - **Dependencies**: Task 7.
  - **Files likely touched**: `frontend/src/App.vue`, `frontend/tests/App.test.ts`, `context/modules.md`, `context/signatures.md`.
  - **Scope**: M (4 files).

### Checkpoint: Complete
- [ ] All acceptance criteria met, `make check` green, context verified, ready for visual review in browser.

---

## Risks and Mitigations

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Branching from `main` misses all existing project scaffolding | High | Branch `feature/frontend-3d-planet` from `feature/architecture-security` (or merge it to `main` first). |
| `jsdom` lacks WebGL context in Vitest | Medium | Keep math/clustering in pure `domain/` (no Three.js); mock `WebGLRenderer`/canvas in `planetScene.test.ts` and `PlanetView.test.ts`. |
| `.dependency-cruiser.mjs` blocks `three` or `components` imports in `domain/` or `application/` | Medium | Enforce strict `infrastructure -> application -> domain` layering from Task 3 onward and run `npm run lint:arch` at every checkpoint. |
| Overlapping 2D labels on the globe | Low | Use angular clustering in `domain/` + back-face culling so only front-facing, non-overlapping clusters/pins render. |

---

## Open Questions

1. **Base Branch**: Should we branch `feature/frontend-3d-planet` off `feature/architecture-security` (current HEAD with all setup) or merge `feature/architecture-security` into `main` first?
2. **Package Approval**: Do you approve installing `three` and `@types/three` in `frontend/package.json`?
3. **City Naming**: For "France" and "Pekin", should the UI labels display **Paris** (or **Paris, France**) and **Beijing** (or **Pekin / Beijing**)?
4. **Default Landing View in `App.vue`**: Should the **3D Planet** be the default landing view (with a header toggle to the existing 2D Plot Grid), or vice versa?
