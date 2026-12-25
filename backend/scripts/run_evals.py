from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

from app.adapters.llm.client import OpenAICompatibleLLMClient
from app.core.config import load_settings
from app.evals import (
    CorpusRetriever,
    EvalRunner,
    EvalSummary,
    LLMJudge,
    compare_against_baseline,
    format_regression_report,
    load_corpus,
    load_golden_dataset,
)
from scripts.calibrate_judge import _OpenAICompatibleJudgeLLMPort

_REPO_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_GOLDEN = _REPO_ROOT / "evals" / "datasets" / "golden.jsonl"
_DEFAULT_CORPUS = _REPO_ROOT / "evals" / "datasets" / "corpus.jsonl"


async def _main() -> int:
    parser = argparse.ArgumentParser(description="Run RE:BURN 3-level EvalRunner.")
    parser.add_argument("--golden", type=Path, default=_DEFAULT_GOLDEN)
    parser.add_argument("--corpus", type=Path, default=_DEFAULT_CORPUS)
    parser.add_argument("--save-baseline", type=Path, default=None)
    parser.add_argument("--compare", type=Path, default=None)
    parser.add_argument("--tolerance", type=float, default=0.05)
    parser.add_argument("--output-report", type=Path, default=None)
    parser.add_argument("--live", action="store_true", help="Enable live LLMJudge evaluation.")
    parser.add_argument("--max-cases", type=int, default=None)
    parser.add_argument("--max-cost-usd", type=float, default=None)
    parser.add_argument("--cost-per-1k-tokens-usd", type=float, default=0.0)
    args = parser.parse_args()

    judge: LLMJudge | None = None
    cost_rate = args.cost_per_1k_tokens_usd
    if args.live:
        settings = load_settings()
        if settings.llm_api_key is None:
            print("ERROR: LLM_API_KEY must be set when running with --live.", file=sys.stderr)
            return 2
        client = OpenAICompatibleLLMClient(
            base_url=settings.llm_base_url,
            api_key=settings.llm_api_key,
            model=settings.llm_model,
            timeout_seconds=settings.llm_timeout_seconds,
        )
        judge = LLMJudge(_OpenAICompatibleJudgeLLMPort(client))
        if cost_rate == 0.0:
            cost_rate = 0.0005

    cases = load_golden_dataset(args.golden)
    corpus = load_corpus(args.corpus)
    runner = EvalRunner(CorpusRetriever(corpus), judge=judge)
    summary = await runner.run(
        cases,
        max_cases=args.max_cases,
        max_cost_usd=args.max_cost_usd,
        cost_per_1k_tokens_usd=cost_rate,
    )

    rendered = json.dumps(summary.model_dump(), ensure_ascii=False, indent=2)
    if args.save_baseline is not None:
        args.save_baseline.parent.mkdir(parents=True, exist_ok=True)
        args.save_baseline.write_text(rendered + "\n", encoding="utf-8")
        print(f"Saved baseline to {args.save_baseline}")

    if args.output_report is not None:
        args.output_report.parent.mkdir(parents=True, exist_ok=True)
        args.output_report.write_text(rendered + "\n", encoding="utf-8")

    if args.compare is not None:
        baseline = EvalSummary.model_validate_json(args.compare.read_text(encoding="utf-8"))
        report = compare_against_baseline(summary, baseline, tolerance=args.tolerance)
        print(format_regression_report(report))
        return 0 if report.passed else 1

    if args.save_baseline is None:
        print(rendered)
    return 0 if summary.passed_cases == summary.total_cases else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(_main()))
