from pydantic import BaseModel, ConfigDict, Field

from app.evals.schemas import EvalSummary

_HARD_INVARIANTS: tuple[tuple[str, str], ...] = (
    ("schema_valid_rate", "Schema Validity"),
    ("citation_integrity_rate", "Citation Integrity"),
    ("abstain_accuracy", "Abstain Check"),
    ("operational_bounds_rate", "Operational Bounds"),
    ("hitl_compliance_rate", "HITL Gate Compliance"),
)

_PROBABILISTIC_METRICS: tuple[tuple[str, str], ...] = (
    ("pass_rate", "Overall Pass Rate"),
    ("mean_recall_at_k", "Mean Recall@K"),
    ("mean_mrr", "Mean MRR"),
    ("tool_selection_accuracy", "Tool Selection Accuracy"),
    ("judge_pass_rate", "LLM Judge Pass Rate"),
)


class MetricDiff(BaseModel):
    """Comparison of a single metric between baseline and candidate."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    metric: str
    baseline: float
    candidate: float
    delta: float
    threshold: float
    passed: bool
    hard_invariant: bool


class RegressionReport(BaseModel):
    """Outcome of comparing a candidate EvalSummary against a saved baseline."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    passed: bool
    tolerance: float = Field(ge=0.0)
    diffs: list[MetricDiff] = Field(default_factory=list)
    failures: list[str] = Field(default_factory=list)


def compare_against_baseline(
    candidate: EvalSummary,
    baseline: EvalSummary,
    *,
    tolerance: float = 0.05,
) -> RegressionReport:
    """Verify hard invariants = 100% and probabilistic metrics >= baseline - tolerance."""
    if tolerance < 0.0:
        raise ValueError("tolerance must be non-negative")

    diffs: list[MetricDiff] = []
    failures: list[str] = []

    for attr, label in _HARD_INVARIANTS:
        base_val = float(getattr(baseline, attr))
        cand_val = float(getattr(candidate, attr))
        ok = cand_val >= 1.0 and cand_val >= base_val
        diffs.append(
            MetricDiff(
                metric=label,
                baseline=round(base_val, 4),
                candidate=round(cand_val, 4),
                delta=round(cand_val - base_val, 4),
                threshold=1.0,
                passed=ok,
                hard_invariant=True,
            )
        )
        if not ok:
            failures.append(
                f"HARD INVARIANT REGRESSION [{label}]: candidate={cand_val:.4f} < 1.0000 (baseline={base_val:.4f})"
            )

    for attr, label in _PROBABILISTIC_METRICS:
        raw_base = getattr(baseline, attr)
        raw_cand = getattr(candidate, attr)
        if raw_base is None or raw_cand is None:
            continue
        base_val = float(raw_base)
        cand_val = float(raw_cand)
        min_allowed = max(0.0, base_val - tolerance)
        ok = cand_val >= min_allowed
        diffs.append(
            MetricDiff(
                metric=label,
                baseline=round(base_val, 4),
                candidate=round(cand_val, 4),
                delta=round(cand_val - base_val, 4),
                threshold=round(min_allowed, 4),
                passed=ok,
                hard_invariant=False,
            )
        )
        if not ok:
            failures.append(
                f"METRIC REGRESSION [{label}]: candidate={cand_val:.4f} < min_allowed={min_allowed:.4f} "
                f"(baseline={base_val:.4f}, tolerance={tolerance:.2f})"
            )

    return RegressionReport(
        passed=not failures,
        tolerance=tolerance,
        diffs=diffs,
        failures=failures,
    )


def format_regression_report(report: RegressionReport) -> str:
    """Format a human-readable diff table for CI logs."""
    lines = [
        f"Eval Regression Gate: {'PASS' if report.passed else 'FAIL'} (tolerance={report.tolerance:.2f})",
    ]
    for diff in report.diffs:
        status = "OK" if diff.passed else "REGRESSION"
        kind = "hard" if diff.hard_invariant else "prob"
        lines.append(
            f"  [{status:10}] ({kind}) {diff.metric}: "
            f"{diff.baseline:.4f} -> {diff.candidate:.4f} (delta={diff.delta:+.4f}, min={diff.threshold:.4f})"
        )
    if report.failures:
        lines.append("Failures:")
        for msg in report.failures:
            lines.append(f"  - {msg}")
    return "\n".join(lines)
