# Codebase Signatures & Symbol Index

Quick-reference catalog of function and method signatures, arguments, and return types.

## [`backend/app/cemetery/storage.py`](../backend/app/cemetery/storage.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `create_database` | `create_database(url: str) -> Engine` | L35 | 1 |
| `initialize` | `initialize(connection: Connection) -> None` | L39 | 2 |
| `grid_rows` | `grid_rows(connection: Connection) -> list[dict[str, int \| float]]` | L63 | 2 |
| `read_grid` | `read_grid(engine: Engine) -> list[dict[str, int \| float]]` | L70 | 1 |
| `update_grid` | `update_grid(engine: Engine, x: int, y: int, price: float) -> list[dict[str, int \| float]]` | L76 | 1 |
| `recalculate` | `recalculate(connection: Connection) -> None` | L88 | 2 |

## [`backend/app/cemetery/valuation.py`](../backend/app/cemetery/valuation.py)

### Classes
- **`class Anchor`** (L6)
- **`class Contribution`** (L13)
- **`class Valuation`** (L19)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `value_plot` | `value_plot(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L25 | 29 |

## [`backend/app/core/config.py`](../backend/app/core/config.py)

### Classes
- **`class AppSettings`** (L7)
  *Application settings with masked secrets in repr, logs, and validation errors.*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `load_settings` | `load_settings() -> AppSettings` | L16 | 2 |
| `redact_secrets` | `redact_secrets(text: str, secrets: Sequence[str \| SecretStr \| None]) -> str` | L26 | 1 |

## [`backend/app/main.py`](../backend/app/main.py)

### Classes
- **`class PlotUpdate`** (L11)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `create_app` | `create_app(database_url: str \| None) -> FastAPI` | L17 | 29 |

## [`backend/app/personas/domain.py`](../backend/app/personas/domain.py)

### Classes
- **`class RawChatMessage`** (L21)
  *Single untrusted chat message from an exported Telegram/WhatsApp archive.*
- **`class ArchiveIngestInput`** (L31)
  *Bounded archive payload for the ingestion/parser pipeline (LLM10).*
- **`class RedactedChunk`** (L40)
  *PII-scrubbed chunk safe for embedding and LLM extraction (LLM02).*
- **`class PersonaChatQuery`** (L51)
  *Bounded user query for the Persona Clone Agent (LLM10).*
- **`class RetrievedFact`** (L60)
  *Biographical fact retrieved from Hybrid RAG, scoped to a single persona.*
- **`class IsolatedPromptContext`** (L71)
  *Prompt payload with system instructions separated from neutralized untrusted data (LLM01).*

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `scrub_pii` | `scrub_pii(text: str) -> str` | L81 | 2 |
| `neutralize_untrusted_text` | `neutralize_untrusted_text(text: str) -> str` | L89 | 2 |
| `redact_archive_messages` | `redact_archive_messages(archive: ArchiveIngestInput) -> list[RedactedChunk]` | L94 | 2 |
| `build_isolated_prompt_context` | `build_isolated_prompt_context(query: PersonaChatQuery, facts: list[RetrievedFact]) -> IsolatedPromptContext` | L107 | 3 |

### Types & Interfaces
- `type_alias MAX_ARCHIVE_MESSAGES` (L5)
- `type_alias MAX_MESSAGE_CHARS` (L6)
- `type_alias MAX_CHAT_QUERY_CHARS` (L7)
- `type_alias MAX_RETRIEVED_FACTS` (L8)
- `type_alias _DELIMITER_TAG_RE` (L18)

## [`backend/mutants/app/cemetery/valuation.py`](../backend/mutants/app/cemetery/valuation.py)

### Classes
- **`class Anchor`** (L10)
- **`class Contribution`** (L17)
- **`class Valuation`** (L23)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `value_plot` | `value_plot(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L31 | 29 |
| `x_value_plot__mutmut_orig` | `x_value_plot__mutmut_orig(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L58 | 0 |
| `x_value_plot__mutmut_1` | `x_value_plot__mutmut_1(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L85 | 0 |
| `x_value_plot__mutmut_2` | `x_value_plot__mutmut_2(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L112 | 0 |
| `x_value_plot__mutmut_3` | `x_value_plot__mutmut_3(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L139 | 0 |
| `x_value_plot__mutmut_4` | `x_value_plot__mutmut_4(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L166 | 0 |
| `x_value_plot__mutmut_5` | `x_value_plot__mutmut_5(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L193 | 0 |
| `x_value_plot__mutmut_6` | `x_value_plot__mutmut_6(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L220 | 0 |
| `x_value_plot__mutmut_7` | `x_value_plot__mutmut_7(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L247 | 0 |
| `x_value_plot__mutmut_8` | `x_value_plot__mutmut_8(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L274 | 0 |
| `x_value_plot__mutmut_9` | `x_value_plot__mutmut_9(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L301 | 0 |
| `x_value_plot__mutmut_10` | `x_value_plot__mutmut_10(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L328 | 0 |
| `x_value_plot__mutmut_11` | `x_value_plot__mutmut_11(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L355 | 0 |
| `x_value_plot__mutmut_12` | `x_value_plot__mutmut_12(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L382 | 0 |
| `x_value_plot__mutmut_13` | `x_value_plot__mutmut_13(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L409 | 0 |
| `x_value_plot__mutmut_14` | `x_value_plot__mutmut_14(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L436 | 0 |
| `x_value_plot__mutmut_15` | `x_value_plot__mutmut_15(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L463 | 0 |
| `x_value_plot__mutmut_16` | `x_value_plot__mutmut_16(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L490 | 0 |
| `x_value_plot__mutmut_17` | `x_value_plot__mutmut_17(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L517 | 0 |
| `x_value_plot__mutmut_18` | `x_value_plot__mutmut_18(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L544 | 0 |
| `x_value_plot__mutmut_19` | `x_value_plot__mutmut_19(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L571 | 0 |
| `x_value_plot__mutmut_20` | `x_value_plot__mutmut_20(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L598 | 0 |
| `x_value_plot__mutmut_21` | `x_value_plot__mutmut_21(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L625 | 0 |
| `x_value_plot__mutmut_22` | `x_value_plot__mutmut_22(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L652 | 0 |
| `x_value_plot__mutmut_23` | `x_value_plot__mutmut_23(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L679 | 0 |
| `x_value_plot__mutmut_24` | `x_value_plot__mutmut_24(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L706 | 0 |
| `x_value_plot__mutmut_25` | `x_value_plot__mutmut_25(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L733 | 0 |
| `x_value_plot__mutmut_26` | `x_value_plot__mutmut_26(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L760 | 0 |
| `x_value_plot__mutmut_27` | `x_value_plot__mutmut_27(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L787 | 0 |
| `x_value_plot__mutmut_28` | `x_value_plot__mutmut_28(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L814 | 0 |
| `x_value_plot__mutmut_29` | `x_value_plot__mutmut_29(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L841 | 0 |
| `x_value_plot__mutmut_30` | `x_value_plot__mutmut_30(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L868 | 0 |
| `x_value_plot__mutmut_31` | `x_value_plot__mutmut_31(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L895 | 0 |
| `x_value_plot__mutmut_32` | `x_value_plot__mutmut_32(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L922 | 0 |
| `x_value_plot__mutmut_33` | `x_value_plot__mutmut_33(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L949 | 0 |
| `x_value_plot__mutmut_34` | `x_value_plot__mutmut_34(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L976 | 0 |
| `x_value_plot__mutmut_35` | `x_value_plot__mutmut_35(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1003 | 0 |
| `x_value_plot__mutmut_36` | `x_value_plot__mutmut_36(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1030 | 0 |
| `x_value_plot__mutmut_37` | `x_value_plot__mutmut_37(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1057 | 0 |
| `x_value_plot__mutmut_38` | `x_value_plot__mutmut_38(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1084 | 0 |
| `x_value_plot__mutmut_39` | `x_value_plot__mutmut_39(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1111 | 0 |
| `x_value_plot__mutmut_40` | `x_value_plot__mutmut_40(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1138 | 0 |
| `x_value_plot__mutmut_41` | `x_value_plot__mutmut_41(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1165 | 0 |
| `x_value_plot__mutmut_42` | `x_value_plot__mutmut_42(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1192 | 0 |
| `x_value_plot__mutmut_43` | `x_value_plot__mutmut_43(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1219 | 0 |
| `x_value_plot__mutmut_44` | `x_value_plot__mutmut_44(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1246 | 0 |
| `x_value_plot__mutmut_45` | `x_value_plot__mutmut_45(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1273 | 0 |
| `x_value_plot__mutmut_46` | `x_value_plot__mutmut_46(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1300 | 0 |
| `x_value_plot__mutmut_47` | `x_value_plot__mutmut_47(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1327 | 0 |
| `x_value_plot__mutmut_48` | `x_value_plot__mutmut_48(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1354 | 0 |
| `x_value_plot__mutmut_49` | `x_value_plot__mutmut_49(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1381 | 0 |
| `x_value_plot__mutmut_50` | `x_value_plot__mutmut_50(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1408 | 0 |
| `x_value_plot__mutmut_51` | `x_value_plot__mutmut_51(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1435 | 0 |
| `x_value_plot__mutmut_52` | `x_value_plot__mutmut_52(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1462 | 0 |
| `x_value_plot__mutmut_53` | `x_value_plot__mutmut_53(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1489 | 0 |
| `x_value_plot__mutmut_54` | `x_value_plot__mutmut_54(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1516 | 0 |
| `x_value_plot__mutmut_55` | `x_value_plot__mutmut_55(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1543 | 0 |
| `x_value_plot__mutmut_56` | `x_value_plot__mutmut_56(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1570 | 0 |
| `x_value_plot__mutmut_57` | `x_value_plot__mutmut_57(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1597 | 0 |
| `x_value_plot__mutmut_58` | `x_value_plot__mutmut_58(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1624 | 0 |
| `x_value_plot__mutmut_59` | `x_value_plot__mutmut_59(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1651 | 0 |
| `x_value_plot__mutmut_60` | `x_value_plot__mutmut_60(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1678 | 0 |
| `x_value_plot__mutmut_61` | `x_value_plot__mutmut_61(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1705 | 0 |
| `x_value_plot__mutmut_62` | `x_value_plot__mutmut_62(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1732 | 0 |
| `x_value_plot__mutmut_63` | `x_value_plot__mutmut_63(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1759 | 0 |
| `x_value_plot__mutmut_64` | `x_value_plot__mutmut_64(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1786 | 0 |
| `x_value_plot__mutmut_65` | `x_value_plot__mutmut_65(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1813 | 0 |
| `x_value_plot__mutmut_66` | `x_value_plot__mutmut_66(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1840 | 0 |
| `x_value_plot__mutmut_67` | `x_value_plot__mutmut_67(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1867 | 0 |
| `x_value_plot__mutmut_68` | `x_value_plot__mutmut_68(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1894 | 0 |
| `x_value_plot__mutmut_69` | `x_value_plot__mutmut_69(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1921 | 0 |
| `x_value_plot__mutmut_70` | `x_value_plot__mutmut_70(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1948 | 0 |
| `x_value_plot__mutmut_71` | `x_value_plot__mutmut_71(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L1975 | 0 |
| `x_value_plot__mutmut_72` | `x_value_plot__mutmut_72(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L2002 | 0 |
| `x_value_plot__mutmut_73` | `x_value_plot__mutmut_73(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L2029 | 0 |
| `x_value_plot__mutmut_74` | `x_value_plot__mutmut_74(plot: tuple[float, float], base_price: float, anchors: list[Anchor]) -> Valuation` | L2056 | 0 |

## [`backend/mutants/tests/test_cemetery.py`](../backend/mutants/tests/test_cemetery.py)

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

## [`backend/mutants/tests/test_health.py`](../backend/mutants/tests/test_health.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_health_returns_ok` | `test_health_returns_ok() -> None` | L6 | 0 |

## [`backend/mutants/tests/test_main.py`](../backend/mutants/tests/test_main.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_root_returns_hello_world` | `test_root_returns_hello_world() -> None` | L6 | 0 |

## [`backend/mutants/tests/test_valuation.py`](../backend/mutants/tests/test_valuation.py)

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

## [`backend/tests/test_config.py`](../backend/tests/test_config.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_secret_str_masks_repr_and_str` | `test_secret_str_masks_repr_and_str() -> None` | L7 | 0 |
| `test_validation_error_hides_secret_input` | `test_validation_error_hides_secret_input() -> None` | L20 | 0 |
| `test_redact_secrets_replaces_raw_and_secret_str` | `test_redact_secrets_replaces_raw_and_secret_str() -> None` | L30 | 0 |
| `test_load_settings_reads_env` | `test_load_settings_reads_env(monkeypatch: pytest.MonkeyPatch) -> None` | L42 | 0 |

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

## [`backend/tests/test_personas_guardrails.py`](../backend/tests/test_personas_guardrails.py)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `test_attack_oversized_archive_message_rejected` | `test_attack_oversized_archive_message_rejected() -> None` | L18 | 0 |
| `test_attack_too_many_archive_messages_rejected` | `test_attack_too_many_archive_messages_rejected() -> None` | L28 | 0 |
| `test_attack_oversized_chat_query_rejected` | `test_attack_oversized_chat_query_rejected() -> None` | L38 | 0 |
| `test_attack_pii_and_secrets_in_archive_are_scrubbed` | `test_attack_pii_and_secrets_in_archive_are_scrubbed() -> None` | L44 | 0 |
| `test_attack_indirect_injection_in_archive_is_neutralized_on_ingest` | `test_attack_indirect_injection_in_archive_is_neutralized_on_ingest() -> None` | L76 | 0 |
| `test_attack_prompt_injection_delimiter_breakout_is_neutralized` | `test_attack_prompt_injection_delimiter_breakout_is_neutralized() -> None` | L98 | 0 |
| `test_attack_cross_tenant_rag_fact_is_blocked` | `test_attack_cross_tenant_rag_fact_is_blocked() -> None` | L124 | 0 |
| `test_attack_excessive_rag_facts_rejected` | `test_attack_excessive_rag_facts_rejected() -> None` | L138 | 0 |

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

## [`frontend/src/cemetery3d/application/planetState.ts`](../frontend/src/cemetery3d/application/planetState.ts)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `createInitialPlanetState` | `createInitialPlanetState() -> PlanetViewState` | L16 | 1 |
| `selectSite` | `selectSite()` | L27 | 2 |
| `focusLocation` | `focusLocation()` | L46 | 2 |
| `selectCluster` | `selectCluster()` | L66 | 1 |
| `setHoveredCluster` | `setHoveredCluster()` | L81 | 1 |
| `clearSelection` | `clearSelection(state: PlanetViewState) -> PlanetViewState` | L92 | 1 |
| `resetPlanetView` | `resetPlanetView()` | L100 | 1 |

### Types & Interfaces
- `interface FlyToTarget` (L4)
- `interface PlanetViewState` (L9)

## [`frontend/src/cemetery3d/domain/clustering.ts`](../frontend/src/cemetery3d/domain/clustering.ts)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `zoomDistanceToThreshold` | `zoomDistanceToThreshold(distance: number, minDist: number, maxDist: number) -> number` | L11 | 1 |
| `computeSphericalCentroid` | `computeSphericalCentroid(sites: readonly CemeterySite[]) -> GeoPoint` | L19 | 1 |
| `findNearestClusterIndex` | `findNearestClusterIndex()` | L42 | 1 |
| `clusterCemeteries` | `clusterCemeteries()` | L64 | 1 |

## [`frontend/src/cemetery3d/domain/coordinates.ts`](../frontend/src/cemetery3d/domain/coordinates.ts)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `latLonToCartesian` | `latLonToCartesian(lat: number, lon: number, radius: number) -> Vec3` | L9 | 4 |
| `angularDistance` | `angularDistance(a: GeoPoint, b: GeoPoint) -> number` | L25 | 2 |

## [`frontend/src/cemetery3d/domain/types.ts`](../frontend/src/cemetery3d/domain/types.ts)

### Types & Interfaces
- `interface GeoPoint` (L2)
- `interface Vec3` (L8)
- `interface CemeterySite` (L15)
- `interface PlanetCluster` (L22)

## [`frontend/src/cemetery3d/infrastructure/planetScene.ts`](../frontend/src/cemetery3d/infrastructure/planetScene.ts)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `createStarfield` | `createStarfield(starCount: number, minRadius: number, maxRadius: number) -> THREE.Points` | L37 | 1 |
| `buildSceneObjects` | `buildSceneObjects(planetRadius: number) -> ` | L59 | 1 |
| `advanceCameraFlyTo` | `advanceCameraFlyTo()` | L103 | 1 |
| `createPlanetScene` | `createPlanetScene()` | L129 | 1 |
| `cancelFlyTo` | `cancelFlyTo() -> void` | L163 | 0 |
| `step` | `step(deltaSeconds = 1 / 60) -> void` | L172 | 3 |
| `loop` | `loop(timestamp: number) -> void` | L184 | 0 |

### Types & Interfaces
- `interface PlanetSceneOptions` (L6)
- `interface ProjectedCluster` (L15)
- `interface PlanetSceneController` (L22)

## [`frontend/src/core/config.ts`](../frontend/src/core/config.ts)

### Classes
- **`class SecretValue`** (L3)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `createSafeConfig` | `createSafeConfig()` | L29 | 1 |
| `redactSecrets` | `redactSecrets()` | L48 | 1 |
| `SecretValue.reveal` | `reveal() -> string` | L10 | 2 |
| `SecretValue.toString` | `toString() -> string` | L14 | 0 |
| `SecretValue.toJSON` | `toJSON() -> string` | L18 | 1 |

### Types & Interfaces
- `interface SafeClientConfig` (L23)

## [`frontend/tests/App.test.ts`](../frontend/tests/App.test.ts)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `mountApp` | `mountApp()` | L60 | 1 |
| `mount` | `mount()` | L71 | 3 |

## [`frontend/tests/cemetery3d/PlanetView.test.ts`](../frontend/tests/cemetery3d/PlanetView.test.ts)

### Functions & Methods
| Symbol | Signature | Line | Callers |
| :--- | :--- | :--- | :--- |
| `mountPlanetView` | `mountPlanetView(onEnterCemetery?: (site: CemeterySite)` | L48 | 0 |
