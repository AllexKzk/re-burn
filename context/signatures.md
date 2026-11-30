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
| `value_plot` | `value_plot(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L25 | 4 |

## [`backend/app/main.py`](../backend/app/main.py)

### Classes
- **`class PlotUpdate`** (L12)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `create_app` | `create_app(database_url: str \| None) -> FastAPI` | L18 | 14 |

## [`backend/tests/test_cemetery.py`](../backend/tests/test_cemetery.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_fresh_grid_is_created_once_and_survives_restart` | `test_fresh_grid_is_created_once_and_survives_restart(tmp_path: Path) -> None` | L13 | 0 |
| `test_existing_larger_grid_preserves_hidden_plots_without_their_influence` | `test_existing_larger_grid_preserves_hidden_plots_without_their_influence(tmp_path: Path) -> None` | L29 | 0 |
| `test_storage_failure_returns_service_unavailable` | `test_storage_failure_returns_service_unavailable(tmp_path: Path) -> None` | L55 | 0 |
| `test_concurrent_first_requests_initialize_postgres_once` | `test_concurrent_first_requests_initialize_postgres_once() -> None` | L67 | 0 |
| `test_edit_recalculates_grid_and_survives_restart` | `test_edit_recalculates_grid_and_survives_restart(tmp_path: Path) -> None` | L83 | 0 |
| `test_edit_adds_and_replaces_contributions` | `test_edit_adds_and_replaces_contributions(tmp_path: Path) -> None` | L97 | 0 |
| `test_invalid_edit_preserves_grid` | `test_invalid_edit_preserves_grid(tmp_path: Path, payload: dict[str, object]) -> None` | L118 | 0 |
| `test_failed_calculation_rolls_back_all_changes` | `test_failed_calculation_rolls_back_all_changes(tmp_path: Path) -> None` | L125 | 0 |
| `test_update_storage_failure_returns_service_unavailable` | `test_update_storage_failure_returns_service_unavailable(tmp_path: Path) -> None` | L136 | 0 |
| `test_postgres_concurrent_edits_preserve_both_anchors` | `test_postgres_concurrent_edits_preserve_both_anchors() -> None` | L145 | 0 |
| `test_nonfinite_price_is_rejected` | `test_nonfinite_price_is_rejected(tmp_path: Path) -> None` | L166 | 0 |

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
| `test_values_plot_with_ordered_anchor_breakdown` | `test_values_plot_with_ordered_anchor_breakdown() -> None` | L6 | 0 |
| `test_empty_and_zero_weight_anchors` | `test_empty_and_zero_weight_anchors() -> None` | L19 | 0 |
| `test_rejects_invalid_inputs_and_nonfinite_results` | `test_rejects_invalid_inputs_and_nonfinite_results(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> None` | L45 | 0 |

## [`frontend/tests/App.test.ts`](../frontend/tests/App.test.ts)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `mount` | `mount()` | L15 | 1 |
