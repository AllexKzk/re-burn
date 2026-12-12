# Todo: 3D Minimalist Pastel Cemetery Planet (`cemetery3d`)

## Phase 1: Branch Setup & Dependencies
- [x] **Task 1**: Create `feature/frontend-3d-planet` branch from `feature/architecture-security` and verify baseline checks (`npm run typecheck && npm run lint && npm run lint:arch && npm run test`).
- [x] **Task 2**: *(Requires user approval)* Install `three` and `@types/three` in `frontend/` and verify `typecheck` & `lint:arch`.

## Checkpoint: Foundation Ready
- [x] Feature branch active, `three` installed, baseline checks pass.

## Phase 2: Pure Domain Layer (`frontend/src/cemetery3d/domain/`)
- [x] **Task 3**: Create `types.ts` and `coordinates.ts` (`latLonToCartesian`, `angularDistance`) + unit tests in `frontend/tests/cemetery3d/coordinates.test.ts`.
- [x] **Task 4**: Create `cities.ts` (NY, Miami, Moscow, Berlin, Paris/France, Tokyo, Beijing/Pekin) and `clustering.ts` (`zoomDistanceToThreshold`, `clusterCemeteries`) + unit tests in `frontend/tests/cemetery3d/clustering.test.ts`.

## Checkpoint: Domain & Clustering Verified
- [x] `npm run lint:arch` passes with zero violations; `coordinates` and `clustering` tests pass.

## Phase 3: Application State & Three.js Scene (`application/` & `infrastructure/`)
- [x] **Task 5**: Create `application/planetState.ts` (cluster zoom-in, cemetery selection, reset) + unit tests in `frontend/tests/cemetery3d/planetState.test.ts`.
- [x] **Task 6**: Create `infrastructure/planetScene.ts` (low-poly pastel planet, orbital ring, starfield, `OrbitControls`, fly-to animation, 3D->2D projection, `dispose()`) + mocked WebGL tests in `frontend/tests/cemetery3d/planetScene.test.ts`.

## Checkpoint: 3D Engine Ready
- [x] `typecheck`, `lint`, `lint:arch`, and `planetScene` tests pass.

## Phase 4: Vue UI Integration & Verification
- [x] **Task 7**: Create `components/PlanetView.vue` (canvas host, cluster badges, cemetery pins, city quick-jump pills, selected cemetery card) + unit tests in `frontend/tests/cemetery3d/PlanetView.test.ts`.
- [x] **Task 8**: Integrate `PlanetView.vue` into `App.vue` (preserving 2D grid access/tests), run `make check` and `npm run build`, and refresh `context/` & symbol graphs per `AGENTS.md` Section 5.

## Checkpoint: Complete
- [x] All checks (`make check`, `npm run build`, `verify_context.py`) pass cleanly.
