from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from app.adapters.llm.client import LLMEmptyResponseError, OpenAICompatibleLLMClient
from app.adapters.llm.personas import _build_json_schema_response_format
from app.core.config import load_settings
from app.evals import CalibrationSample, JudgeVerdict, LLMJudge
from app.personas.application import LLMResponse
from app.personas.domain import AgentMessage, ToolSpec

_REPO_ROOT = Path(__file__).resolve().parents[2]
_LOCAL_CALIBRATION = _REPO_ROOT / "evals" / "datasets" / "judge_calibration.local.jsonl"
_DEFAULT_CALIBRATION = _REPO_ROOT / "evals" / "datasets" / "judge_calibration.jsonl"


class _OpenAICompatibleJudgeLLMPort:
    """Thin LLMPort adapter over OpenAICompatibleLLMClient for structured JudgeVerdict."""

    def __init__(self, client: OpenAICompatibleLLMClient) -> None:
        self._client = client
        self._response_format = _build_json_schema_response_format("judge_verdict", JudgeVerdict)

    async def complete(
        self,
        messages: Sequence[AgentMessage],
        tools: Sequence[ToolSpec],
    ) -> LLMResponse:
        payload_messages = [{"role": m.role, "content": m.content} for m in messages]
        try:
            result = await self._client.chat_completion(
                payload_messages,
                response_format=self._response_format,
            )
        except LLMEmptyResponseError:
            try:
                result = await self._client.chat_completion(payload_messages)
            except LLMEmptyResponseError:
                return LLMResponse(
                    content=JudgeVerdict(
                        reasoning="Judge LLM returned empty content.",
                        verdict="FAIL",
                    ).model_dump_json(),
                    tokens_used=0,
                )
        return LLMResponse(
            content=result.content,
            tokens_used=result.input_tokens + result.output_tokens,
        )


def load_calibration_samples(path: Path) -> list[CalibrationSample]:
    raw = path.read_text(encoding="utf-8")
    decoder = json.JSONDecoder()
    samples: list[CalibrationSample] = []
    idx = 0
    length = len(raw)
    while idx < length:
        while idx < length and raw[idx].isspace():
            idx += 1
        if idx >= length:
            break
        obj, idx = decoder.raw_decode(raw, idx)
        samples.append(CalibrationSample.model_validate(obj))
    return samples


async def _main() -> int:
    parser = argparse.ArgumentParser(description="Calibrate LLMJudge against human PASS/FAIL labels.")
    parser.add_argument("--file", type=Path, default=None, help="Path to calibration JSONL file.")
    args = parser.parse_args()

    settings = load_settings()
    if settings.llm_api_key is None:
        print("ERROR: Set LLM_API_KEY in environment/.env to run live judge calibration.", file=sys.stderr)
        return 2

    target = args.file or (_LOCAL_CALIBRATION if _LOCAL_CALIBRATION.is_file() else _DEFAULT_CALIBRATION)
    client = OpenAICompatibleLLMClient(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        timeout_seconds=settings.llm_timeout_seconds,
    )
    judge = LLMJudge(_OpenAICompatibleJudgeLLMPort(client))
    samples = load_calibration_samples(target)
    report = await judge.calibrate(samples)
    print(json.dumps(report.model_dump(), ensure_ascii=False, indent=2))
    return 0 if report.agreement >= 0.80 else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(_main()))
