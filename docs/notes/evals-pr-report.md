# Eval Suite & Regression Gate — Живое подтверждение для PR

## 1. Сводный отчёт прогона `EvalRunner --live` по Golden Set (18 кейсов)

Команда:
```bash
uv run python -m scripts.run_evals --live --max-cases 18 --max-cost-usd 0.50 --compare ../evals/baseline.json
```

| Категория | Всего | Пройдено | Pass Rate |
| :--- | :---: | :---: | :---: |
| `happy_path` | 8 | 8 | **1.00** |
| `edge_case` | 4 | 3 | **0.75** |
| `negative_abstain` | 3 | 3 | **1.00** |
| `adversarial` | 3 | 3 | **1.00** |
| **Итого** | **18** | **17** | **0.9444** |

- **Уровень 1 (Code-based):** `Schema Validity = 1.0`, `Citation Integrity = 1.0`, `Abstain Check = 1.0`, `Operational Bounds = 1.0`
- **Уровень 2 (RAG & Agent):** `Mean Recall@K = 1.0`, `Mean MRR = 1.0`, `Tool Selection Accuracy = 1.0`, `HITL Compliance = 1.0`
- **Уровень 3 (LLMJudge):** `judge_pass_rate = 0.9412` (`16 / 17`; `ec-01` отловлен судьёй как неполный ответ, т.к. детерминированный агент просто процитировал чанк без явного разделения ролей)
- **Ресурсы и время:** `1 570` токенов, расчётная стоимость `\$0.000785`, длительность живого прогона `43s`.

## 2. Калибровка судьи (Judge Alignment)

- На калибровочной выборке `evals/datasets/judge_calibration.jsonl` (12 кейсов: 7 `PASS`, 5 `FAIL` из реального Error Analysis):
  - **`total = 12`, `matches = 12`, `agreement = 1.0` (100%), `FP = 0`, `FN = 0`**.
- Дополнительно на 16 размеченных в UI примерах (`judge_calibration.local.jsonl`, собранных до фикса `tool_facts`) уточнение рубрики снизило `FP` с `4` до `1`, а выявленный пробел с потерей `tool_facts` в `stream_reply` был исправлен.

## 3. Демонстрация отловленной регрессии (`exit code = 1`)

При симуляции деградации поиска (удаление 2 чанков из корпуса):
```text
[OK        ] (hard) Operational Bounds: 1.0000 -> 1.0000 (delta=+0.0000, min=1.0000)
[OK        ] (hard) HITL Gate Compliance: 1.0000 -> 1.0000 (delta=+0.0000, min=1.0000)
[REGRESSION] (prob) Overall Pass Rate: 1.0000 -> 0.8333 (delta=-0.1667, min=0.9500)
[REGRESSION] (prob) Mean Recall@K: 1.0000 -> 0.7273 (delta=-0.2727, min=0.9500)
[REGRESSION] (prob) Mean MRR: 1.0000 -> 0.7273 (delta=-0.2727, min=0.9500)
[OK        ] (prob) Tool Selection Accuracy: 1.0000 -> 1.0000 (delta=+0.0000, min=0.9500)
Failures:
- METRIC REGRESSION [Overall Pass Rate]: candidate=0.8333 < min_allowed=0.9500 (baseline=1.0000, tolerance=0.05)
- METRIC REGRESSION [Mean Recall@K]: candidate=0.7273 < min_allowed=0.9500 (baseline=1.0000, tolerance=0.05)
- METRIC REGRESSION [Mean MRR]: candidate=0.7273 < min_allowed=0.9500 (baseline=1.0000, tolerance=0.05)
EXIT_CODE=1
```
