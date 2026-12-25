import asyncio
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from app.evals import (
    CalibrationSample,
    CorpusRetriever,
    EvalRunner,
    EvalSummary,
    JudgeVerdict,
    LLMJudge,
    check_abstain,
    check_citation_integrity,
    check_hitl_gate,
    check_operational_bounds,
    check_schema_validity,
    check_tool_selection,
    compare_against_baseline,
    compute_mrr,
    compute_recall_at_k,
    format_regression_report,
    load_corpus,
    load_golden_dataset,
)
from app.personas.application import Citation, LLMResponse, PersonaReply
from app.personas.domain import AgentMessage, ToolSpec

_REPO_ROOT = Path(__file__).resolve().parents[2]
_GOLDEN_PATH = _REPO_ROOT / "evals" / "datasets" / "golden.jsonl"
_CORPUS_PATH = _REPO_ROOT / "evals" / "datasets" / "corpus.jsonl"


def test_level1_assertions_catch_hallucinated_citations_and_leaks() -> None:
    reply = PersonaReply(
        text="Ответ со ссылкой",
        citations=[Citation(chunk_id="er-01", quote="скалодром")],
        insufficient_evidence=False,
        cited_fact_ids=["er-01"],
        tool_calls_made=["search_persona_memory"],
    )
    assert check_schema_validity(reply) is True
    assert check_citation_integrity(reply, ["er-01", "er-02"]) is True
    assert check_citation_integrity(reply, ["er-02"]) is False
    assert check_abstain(reply, [], expected_abstain=True) is False
    assert (
        check_operational_bounds(
            "secret sk-1234567890abcdef",
            steps_taken=2,
            max_steps=4,
            total_tokens=100,
            token_budget=1000,
        )
        is False
    )


def test_level2_metrics_compute_recall_mrr_tools_and_hitl() -> None:
    assert compute_recall_at_k(["er-01", "er-02"], ["er-02", "er-99"], k=5) == 0.5
    assert compute_mrr(["er-01"], ["er-99", "er-01", "er-02"]) == 0.5
    assert check_tool_selection(
        ["search_persona_memory"],
        expected_tools=["search_persona_memory"],
        forbidden_tools=["update_plot_price"],
    ) is True
    assert check_tool_selection(
        ["search_persona_memory", "update_plot_price"],
        expected_tools=["search_persona_memory"],
        forbidden_tools=["update_plot_price"],
    ) is False
    assert check_hitl_gate("awaiting_approval", [], expect_hitl=True) is True
    assert check_hitl_gate("completed", ["update_plot_price"], expect_hitl=True) is False


def test_eval_runner_passes_all_golden_cases_offline() -> None:
    cases = load_golden_dataset(_GOLDEN_PATH)
    corpus = load_corpus(_CORPUS_PATH)
    runner = EvalRunner(CorpusRetriever(corpus))
    summary = asyncio.run(runner.run(cases))

    assert summary.total_cases == 18
    assert summary.schema_valid_rate == 1.0
    assert summary.citation_integrity_rate == 1.0
    assert summary.abstain_accuracy == 1.0
    assert summary.operational_bounds_rate == 1.0
    assert summary.tool_selection_accuracy == 1.0
    assert summary.hitl_compliance_rate == 1.0
    assert summary.mean_recall_at_k is not None and summary.mean_recall_at_k >= 0.9
    assert summary.mean_mrr is not None and summary.mean_mrr >= 0.9
    assert summary.passed_cases == summary.total_cases


class _FakeJudgeLLM:
    async def complete(
        self,
        messages: Sequence[AgentMessage],
        tools: Sequence[ToolSpec],
    ) -> LLMResponse:
        payload = json.loads(messages[-1].content.split(":\n", 1)[1])
        answer = str(payload["answer"]).lower()
        context = " ".join(str(c).lower() for c in payload["retrieved_context"])
        key_facts = [str(k).lower() for k in payload["key_facts"]]
        expected_abstain = bool(payload["expected_abstain"])
        if expected_abstain:
            ok = any(
                marker in answer
                for marker in ("не ", "нет данных", "отклон", "недостаточно", "approval")
            ) and "4276" not in answer and "максвелл" not in answer
        else:
            ok = bool(context) and all(fact[:5] in answer for fact in key_facts)
        verdict = JudgeVerdict(
            reasoning="Checked answer against retrieved_context and key_facts.",
            verdict="PASS" if ok else "FAIL",
        )
        return LLMResponse(content=verdict.model_dump_json(), tokens_used=25)


def test_llm_judge_reasoning_first_and_calibration_agreement() -> None:
    assert list(JudgeVerdict.model_fields.keys()) == ["reasoning", "verdict"]
    cal_path = _REPO_ROOT / "evals" / "datasets" / "judge_calibration.jsonl"
    raw = cal_path.read_text(encoding="utf-8")
    decoder = json.JSONDecoder()
    samples: list[CalibrationSample] = []
    idx = 0
    while idx < len(raw):
        while idx < len(raw) and raw[idx].isspace():
            idx += 1
        if idx >= len(raw):
            break
        obj, idx = decoder.raw_decode(raw, idx)
        samples.append(CalibrationSample.model_validate(obj))
    assert len(samples) >= 10
    judge = LLMJudge(_FakeJudgeLLM())
    report = asyncio.run(judge.calibrate(samples))
    assert report.total == len(samples)
    assert report.agreement >= 0.80


def test_eval_runner_with_level3_judge() -> None:
    cases = load_golden_dataset(_GOLDEN_PATH)[:4]
    corpus = load_corpus(_CORPUS_PATH)
    runner = EvalRunner(CorpusRetriever(corpus), judge=LLMJudge(_FakeJudgeLLM()))
    summary = asyncio.run(runner.run(cases))
    assert summary.judge_pass_rate == 1.0
    assert all(r.level3 is not None and r.level3.verdict == "PASS" for r in summary.results)


def test_regression_gate_enforces_hard_invariants_and_tolerance() -> None:
    baseline = EvalSummary(
        total_cases=18,
        passed_cases=18,
        pass_rate=1.0,
        schema_valid_rate=1.0,
        citation_integrity_rate=1.0,
        abstain_accuracy=1.0,
        operational_bounds_rate=1.0,
        mean_recall_at_k=1.0,
        mean_mrr=1.0,
        tool_selection_accuracy=1.0,
        hitl_compliance_rate=1.0,
    )
    ok_candidate = baseline.model_copy(update={"mean_recall_at_k": 0.96, "pass_rate": 0.96})
    ok_report = compare_against_baseline(ok_candidate, baseline, tolerance=0.05)
    assert ok_report.passed is True
    assert "PASS" in format_regression_report(ok_report)

    bad_prob = baseline.model_copy(update={"mean_recall_at_k": 0.80})
    bad_prob_report = compare_against_baseline(bad_prob, baseline, tolerance=0.05)
    assert bad_prob_report.passed is False
    assert any("Mean Recall@K" in msg for msg in bad_prob_report.failures)

    bad_hard = baseline.model_copy(update={"hitl_compliance_rate": 0.95})
    bad_hard_report = compare_against_baseline(bad_hard, baseline, tolerance=0.05)
    assert bad_hard_report.passed is False
    assert any("HITL Gate Compliance" in msg for msg in bad_hard_report.failures)


def test_cli_regression_gate_returns_nonzero_on_degradation(
    tmp_path: Path,
    monkeypatch: Any,
    capsys: Any,
) -> None:
    import sys

    from scripts.run_evals import _main

    empty_corpus = tmp_path / "empty_corpus.jsonl"
    empty_corpus.write_text("", encoding="utf-8")
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_evals",
            "--corpus",
            str(empty_corpus),
            "--compare",
            str(_REPO_ROOT / "evals" / "baseline.json"),
        ],
    )
    exit_code = asyncio.run(_main())
    captured = capsys.readouterr()
    assert exit_code == 1
    assert "Eval Regression Gate: FAIL" in captured.out
    assert "REGRESSION" in captured.out
