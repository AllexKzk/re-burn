# Codebase Signatures & Symbol Index

Quick-reference catalog of function and method signatures, arguments, and return types.

## [`backend/app/cemetery/storage.py`](../backend/app/cemetery/storage.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `create_database` | `create_database(url: str) -> Engine` | L34 | 1 |
| `initialize` | `initialize(connection: Connection) -> None` | L38 | 2 |
| `grid_rows` | `grid_rows(connection: Connection) -> list[dict[str, int \| float]]` | L62 | 2 |
| `read_grid` | `read_grid(engine: Engine) -> list[dict[str, int \| float]]` | L69 | 1 |
| `update_grid` | `update_grid(engine: Engine, x: int, y: int, price: float) -> list[dict[str, int \| float]]` | L75 | 1 |
| `recalculate` | `recalculate(connection: Connection) -> None` | L87 | 2 |

## [`backend/app/cemetery/valuation.py`](../backend/app/cemetery/valuation.py)

### Classes
- **`class Anchor`** (L6)
- **`class Contribution`** (L13)
- **`class Valuation`** (L19)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `value_plot` | `value_plot(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L25 | 15 |

## [`backend/app/main.py`](../backend/app/main.py)

### Classes
- **`class PlotUpdate`** (L12)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `create_app` | `create_app(database_url: str \| None) -> FastAPI` | L18 | 15 |

## [`backend/tests/test_cemetery.py`](../backend/tests/test_cemetery.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_fresh_grid_is_created_once_and_survives_restart` | `test_fresh_grid_is_created_once_and_survives_restart(tmp_path: Path) -> None` | L15 | 0 |
| `test_existing_larger_grid_preserves_hidden_plots_without_their_influence` | `test_existing_larger_grid_preserves_hidden_plots_without_their_influence(tmp_path: Path) -> None` | L31 | 0 |
| `test_storage_failure_returns_service_unavailable` | `test_storage_failure_returns_service_unavailable(tmp_path: Path) -> None` | L57 | 0 |
| `test_concurrent_first_requests_initialize_postgres_once` | `test_concurrent_first_requests_initialize_postgres_once() -> None` | L69 | 0 |
| `test_edit_recalculates_grid_and_survives_restart` | `test_edit_recalculates_grid_and_survives_restart(tmp_path: Path) -> None` | L85 | 0 |
| `test_edit_adds_and_replaces_contributions` | `test_edit_adds_and_replaces_contributions(tmp_path: Path) -> None` | L99 | 0 |
| `test_invalid_edit_preserves_grid` | `test_invalid_edit_preserves_grid(tmp_path: Path, payload: dict[str, object]) -> None` | L120 | 0 |
| `test_failed_calculation_rolls_back_all_changes` | `test_failed_calculation_rolls_back_all_changes(tmp_path: Path) -> None` | L127 | 0 |
| `test_update_storage_failure_returns_service_unavailable` | `test_update_storage_failure_returns_service_unavailable(tmp_path: Path) -> None` | L138 | 0 |
| `test_postgres_concurrent_edits_preserve_both_anchors` | `test_postgres_concurrent_edits_preserve_both_anchors() -> None` | L147 | 0 |
| `test_nonfinite_price_is_rejected` | `test_nonfinite_price_is_rejected(tmp_path: Path) -> None` | L168 | 0 |
| `dirty_client` | `dirty_client(tmp_path_factory: pytest.TempPathFactory) -> TestClient` | L187 | 0 |
| `test_property_dirty_field_values_are_rejected` | `test_property_dirty_field_values_are_rejected(dirty_client: TestClient, payload: dict[str, object]) -> None` | L200 | 0 |
| `test_property_dirty_raw_bodies_are_rejected` | `test_property_dirty_raw_bodies_are_rejected(dirty_client: TestClient, raw_body: str \| bytes) -> None` | L219 | 0 |

## [`backend/tests/test_health.py`](../backend/tests/test_health.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_health_returns_ok` | `test_health_returns_ok() -> None` | L6 | 0 |

## [`backend/tests/test_main.py`](../backend/tests/test_main.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_root_returns_hello_world` | `test_root_returns_hello_world() -> None` | L6 | 0 |

## [`backend/tests/test_valuation.py`](../backend/tests/test_valuation.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_values_plot_with_ordered_anchor_breakdown` | `test_values_plot_with_ordered_anchor_breakdown() -> None` | L10 | 0 |
| `test_empty_and_zero_weight_anchors` | `test_empty_and_zero_weight_anchors() -> None` | L23 | 0 |
| `test_rejects_invalid_inputs_and_nonfinite_results` | `test_rejects_invalid_inputs_and_nonfinite_results(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> None` | L49 | 0 |
| `test_property_bounds_and_structure` | `test_property_bounds_and_structure(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> None` | L70 | 0 |
| `test_property_translation_invariance` | `test_property_translation_invariance(plot: tuple[float, float], shift: tuple[float, float], base_price: float, anchors: list[Anchor]) -> None` | L96 | 0 |
| `test_property_rotation_and_reflection_invariance` | `test_property_rotation_and_reflection_invariance(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> None` | L120 | 0 |
| `test_property_monotonic_in_weight` | `test_property_monotonic_in_weight(plot: tuple[float, float], base_price: float, pos: tuple[float, float], w1: float, w2: float, decay: float, rest: list[Anchor]) -> None` | L150 | 0 |
| `test_property_monotonic_in_decay` | `test_property_monotonic_in_decay(plot: tuple[float, float], base_price: float, pos: tuple[float, float], weight: float, d1: float, d2: float, rest: list[Anchor]) -> None` | L177 | 0 |
| `test_property_monotonic_in_distance` | `test_property_monotonic_in_distance(p1: tuple[float, float], p2: tuple[float, float], base_price: float, anchor: Anchor) -> None` | L196 | 0 |
| `test_property_rejects_nonfinite_plot` | `test_property_rejects_nonfinite_plot(bad_plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> None` | L221 | 0 |
| `test_property_rejects_invalid_base_price` | `test_property_rejects_invalid_base_price(plot: tuple[float, float], bad_base_price: float, anchors: list[Anchor]) -> None` | L237 | 0 |
| `test_property_rejects_invalid_anchor` | `test_property_rejects_invalid_anchor(plot: tuple[float, float], base_price: float, bad_anchor: Anchor) -> None` | L281 | 0 |
| `test_property_subnormal_and_tiny_decay_underflows_safely` | `test_property_subnormal_and_tiny_decay_underflows_safely(plot: tuple[float, float], base_price: float, pos: tuple[float, float], weight: float, decay: float) -> None` | L294 | 0 |
| `test_normalizes_negative_zero_to_positive_zero` | `test_normalizes_negative_zero_to_positive_zero() -> None` | L308 | 0 |

## [`frontend/tests/App.test.ts`](../frontend/tests/App.test.ts)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `mount` | `mount()` | L15 | 1 |
