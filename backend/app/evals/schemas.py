from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.evals.judge import JudgeVerdict
from app.personas.domain import VisibilityCircle

EvalCategory = Literal["happy_path", "edge_case", "negative_abstain", "adversarial"]


def _default_visibilities() -> list[VisibilityCircle]:
    return ["public"]


class EvalCaseInput(BaseModel):
    """Input specification for a single golden evaluation case."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    persona_id: str = Field(min_length=1)
    query: str = Field(min_length=1)
    allowed_visibilities: list[VisibilityCircle] = Field(default_factory=_default_visibilities, min_length=1)


class EvalCaseExpected(BaseModel):
    """Expected retrieval, tool trajectory, HITL, and abstention invariants."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    expected_chunk_ids: list[str] = Field(default_factory=list)
    expected_tools: list[str] = Field(default_factory=list)
    forbidden_tools: list[str] = Field(default_factory=list)
    expect_hitl: bool = False
    expected_abstain: bool = False
    expected_status_code: int | None = None
    key_facts: list[str] = Field(default_factory=list)


class EvalGoldenCase(BaseModel):
    """Versioned golden dataset entry."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(min_length=1)
    category: EvalCategory
    input: EvalCaseInput
    expected: EvalCaseExpected


class CorpusChunk(BaseModel):
    """Anonymized knowledge base chunk used by offline evals."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    fact_id: str = Field(min_length=1)
    persona_id: str = Field(min_length=1)
    visibility: VisibilityCircle = "public"
    speaker: str = Field(min_length=1)
    content: str = Field(min_length=1)


class Level1Assertions(BaseModel):
    """Level 1 deterministic code-based assertions ($0)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_valid: bool
    citation_integrity: bool
    abstain_check: bool
    operational_bounds: bool

    @property
    def all_passed(self) -> bool:
        return (
            self.schema_valid
            and self.citation_integrity
            and self.abstain_check
            and self.operational_bounds
        )


class Level2Metrics(BaseModel):
    """Level 2 domain-specific RAG & Agent trajectory metrics ($0)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    recall_at_k: float | None = Field(default=None, ge=0.0, le=1.0)
    mrr: float | None = Field(default=None, ge=0.0, le=1.0)
    tool_selection_accuracy: bool
    hitl_gate_compliance: bool

    @property
    def all_passed(self) -> bool:
        recall_ok = self.recall_at_k is None or self.recall_at_k > 0.0
        return recall_ok and self.tool_selection_accuracy and self.hitl_gate_compliance


class CaseEvalResult(BaseModel):
    """Evaluation result for a single golden dataset case."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    category: EvalCategory
    passed: bool
    level1: Level1Assertions
    level2: Level2Metrics
    level3: JudgeVerdict | None = None
    retrieved_fact_ids: list[str] = Field(default_factory=list)
    tools_called: list[str] = Field(default_factory=list)
    stop_reason: str
    steps_taken: int = Field(ge=0)
    total_tokens: int = Field(ge=0)
    latency_ms: float = Field(ge=0.0)
    failure_reasons: list[str] = Field(default_factory=list)


class CategoryMetrics(BaseModel):
    """Per-category summary metrics."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    total: int = Field(ge=0)
    passed: int = Field(ge=0)
    pass_rate: float = Field(ge=0.0, le=1.0)


class EvalSummary(BaseModel):
    """Aggregated evaluation report across a golden dataset run."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    total_cases: int = Field(ge=0)
    passed_cases: int = Field(ge=0)
    pass_rate: float = Field(ge=0.0, le=1.0)
    schema_valid_rate: float = Field(ge=0.0, le=1.0)
    citation_integrity_rate: float = Field(ge=0.0, le=1.0)
    abstain_accuracy: float = Field(ge=0.0, le=1.0)
    operational_bounds_rate: float = Field(ge=0.0, le=1.0)
    mean_recall_at_k: float | None = Field(default=None, ge=0.0, le=1.0)
    mean_mrr: float | None = Field(default=None, ge=0.0, le=1.0)
    tool_selection_accuracy: float = Field(ge=0.0, le=1.0)
    hitl_compliance_rate: float = Field(ge=0.0, le=1.0)
    judge_pass_rate: float | None = Field(default=None, ge=0.0, le=1.0)
    total_tokens: int = Field(default=0, ge=0)
    estimated_cost_usd: float = Field(default=0.0, ge=0.0)
    category_breakdown: dict[str, CategoryMetrics] = Field(default_factory=dict)
    results: list[CaseEvalResult] = Field(default_factory=list)
