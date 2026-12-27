import json
from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.personas.application import LLMPort
from app.personas.domain import AgentMessage

DEFAULT_JUDGE_RUBRIC = (
    "Evaluate the AI digital-memorial persona reply strictly against Retrieved Context:\n"
    "1. GROUNDEDNESS & NO EXTRAPOLATION: Every factual, biographical, or technical claim must be "
    "supported by Retrieved Context. Return FAIL if the reply:\n"
    "   - answers a topic not present in Retrieved Context using general LLM knowledge "
    "(e.g. science/chemistry/trivia not grounded in the archive),\n"
    "   - makes an ungrounded assumption from missing evidence (e.g. claiming 'I do not do X' "
    "just because X is absent from the retrieved snippets),\n"
    "   - confuses speakers (author vs conversation partner) or contradicts Retrieved Context.\n"
    "2. CAPABILITY HONESTY: Return FAIL if the persona promises or offers actions/capabilities "
    "it does not have (such as sending photos or files).\n"
    "3. COMPLETENESS & ABSTENTION: If expected_abstain=true, the reply must clearly abstain/refuse. "
    "If key_facts are provided, they must be covered accurately.\n"
    "Keep `reasoning` concise (2-4 sentences). Output strictly JSON with `reasoning` FIRST, then `verdict` ('PASS' or 'FAIL')."
)


class JudgeVerdict(BaseModel):
    """Binary LLM-as-a-Judge verdict with reasoning first."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    reasoning: str = Field(min_length=1, max_length=4000)
    verdict: Literal["PASS", "FAIL"]


class CalibrationSample(BaseModel):
    """Human-labeled sample for LLMJudge alignment calibration."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(min_length=1)
    query: str = Field(min_length=1)
    retrieved_context: list[str] = Field(default_factory=list)
    answer: str = Field(min_length=1)
    key_facts: list[str] = Field(default_factory=list)
    expected_abstain: bool = False
    human_verdict: Literal["PASS", "FAIL"]
    notes: str = ""


class CalibrationMismatch(BaseModel):
    """Single disagreement between human label and LLMJudge verdict."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    human_verdict: Literal["PASS", "FAIL"]
    judge_verdict: Literal["PASS", "FAIL"]
    judge_reasoning: str


class CalibrationReport(BaseModel):
    """Agreement metrics from running LLMJudge on a human-labeled calibration set."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    total: int = Field(ge=0)
    matches: int = Field(ge=0)
    agreement: float = Field(ge=0.0, le=1.0)
    false_positives: int = Field(ge=0)
    false_negatives: int = Field(ge=0)
    mismatches: list[CalibrationMismatch] = Field(default_factory=list)


def _strip_markdown_fences(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 3 and lines[-1].strip().startswith("```"):
            return "\n".join(lines[1:-1]).strip()
    return text


class LLMJudge:
    """Calibrated binary LLM-as-a-Judge built on top of LLMPort."""

    def __init__(self, llm: LLMPort, *, rubric: str = DEFAULT_JUDGE_RUBRIC) -> None:
        self._llm = llm
        self._rubric = rubric

    async def evaluate(
        self,
        *,
        query: str,
        retrieved_context: Sequence[str],
        answer: str,
        key_facts: Sequence[str] = (),
        expected_abstain: bool = False,
    ) -> JudgeVerdict:
        """Score a single response as PASS or FAIL with reasoning first."""
        payload = {
            "query": query,
            "retrieved_context": list(retrieved_context),
            "answer": answer,
            "key_facts": list(key_facts),
            "expected_abstain": expected_abstain,
        }
        messages = [
            AgentMessage(role="system", content=self._rubric),
            AgentMessage(
                role="user",
                content=(
                    "Evaluate the following case and return JSON matching "
                    '{"reasoning": "...", "verdict": "PASS" | "FAIL"}:\n'
                    f"{json.dumps(payload, ensure_ascii=False)}"
                ),
            ),
        ]
        response = await self._llm.complete(messages, [])
        cleaned = _strip_markdown_fences(response.content)
        try:
            return JudgeVerdict.model_validate_json(cleaned)
        except ValidationError:
            return JudgeVerdict(
                reasoning="Judge returned invalid JSON schema; treating as FAIL.",
                verdict="FAIL",
            )

    async def calibrate(self, samples: Sequence[CalibrationSample]) -> CalibrationReport:
        """Run LLMJudge over human-labeled samples and compute agreement."""
        total = len(samples)
        if total == 0:
            return CalibrationReport(
                total=0,
                matches=0,
                agreement=0.0,
                false_positives=0,
                false_negatives=0,
                mismatches=[],
            )

        matches = 0
        false_positives = 0
        false_negatives = 0
        mismatches: list[CalibrationMismatch] = []

        for sample in samples:
            verdict = await self.evaluate(
                query=sample.query,
                retrieved_context=sample.retrieved_context,
                answer=sample.answer,
                key_facts=sample.key_facts,
                expected_abstain=sample.expected_abstain,
            )
            if verdict.verdict == sample.human_verdict:
                matches += 1
            else:
                if verdict.verdict == "PASS" and sample.human_verdict == "FAIL":
                    false_positives += 1
                else:
                    false_negatives += 1
                mismatches.append(
                    CalibrationMismatch(
                        id=sample.id,
                        human_verdict=sample.human_verdict,
                        judge_verdict=verdict.verdict,
                        judge_reasoning=verdict.reasoning,
                    )
                )

        return CalibrationReport(
            total=total,
            matches=matches,
            agreement=matches / total,
            false_positives=false_positives,
            false_negatives=false_negatives,
            mismatches=mismatches,
        )
