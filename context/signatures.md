# Codebase Signatures & Symbol Index

Quick-reference catalog of function and method signatures, arguments, and return types.

## [`backend/app/cemetery/valuation.py`](../backend/app/cemetery/valuation.py)

### Classes
- **`class Anchor`** (L6)
- **`class Contribution`** (L13)
- **`class Valuation`** (L19)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `value_plot` | `value_plot(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L25 | 3 |

## [`backend/app/main.py`](../backend/app/main.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `create_app` | `create_app() -> FastAPI` | L4 | 3 |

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
