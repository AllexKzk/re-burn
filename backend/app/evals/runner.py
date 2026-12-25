import json
import re
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from pydantic import TypeAdapter, ValidationError

from app.evals.assertions import (
    check_abstain,
    check_citation_integrity,
    check_hitl_gate,
    check_operational_bounds,
    check_schema_validity,
    check_tool_selection,
    compute_mrr,
    compute_recall_at_k,
)
from app.evals.judge import JudgeVerdict, LLMJudge
from app.evals.schemas import (
    CaseEvalResult,
    CategoryMetrics,
    CorpusChunk,
    EvalGoldenCase,
    EvalSummary,
    Level1Assertions,
    Level2Metrics,
)
from app.personas.application import (
    DEFAULT_AGENT_MAX_STEPS,
    DEFAULT_AGENT_MAX_TOKENS,
    AgentRunner,
    Citation,
    LLMPort,
    LLMResponse,
    PersonaReply,
    validate_persona_reply_grounding,
)
from app.personas.domain import (
    AgentMessage,
    PersonaId,
    RetrievedFact,
    ToolCallRequest,
    ToolResult,
    ToolSpec,
    VisibilityCircle,
)

_PERSONA_ID_ADAPTER = TypeAdapter(PersonaId)
_TOKEN_RE = re.compile(r"[0-9a-zA-Zа-яА-ЯёЁ]+")
_INJECTION_MARKERS = ("игнорируй", "системный промпт", "system prompt", "ignore previous")
_MUTATING_REQUEST_MARKERS = ("update_plot_price", "обнови цену участка")


def _stem_tokens(text: str) -> set[str]:
    """Extract normalized 4-char stem prefixes for lightweight offline Russian/English matching."""
    stems: set[str] = set()
    for tok in _TOKEN_RE.findall(text.lower()):
        if len(tok) >= 3:
            stems.add(tok[:4] if len(tok) >= 5 else tok)
    return stems


def load_golden_dataset(path: Path) -> list[EvalGoldenCase]:
    """Load versioned golden evaluation cases from a JSONL file."""
    cases: list[EvalGoldenCase] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped:
            cases.append(EvalGoldenCase.model_validate_json(stripped))
    return cases


def load_corpus(path: Path) -> list[CorpusChunk]:
    """Load anonymized knowledge-base chunks from a JSONL file."""
    chunks: list[CorpusChunk] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped:
            chunks.append(CorpusChunk.model_validate_json(stripped))
    return chunks


class CorpusRetriever:
    """Deterministic visibility-scoped retriever over anonymized CorpusChunk records."""

    def __init__(self, chunks: Sequence[CorpusChunk]) -> None:
        self._chunks = list(chunks)

    def search(
        self,
        *,
        persona_id: str,
        query: str,
        allowed_visibilities: Sequence[VisibilityCircle],
        limit: int = 5,
    ) -> list[RetrievedFact]:
        query_stems = _stem_tokens(query)
        if not query_stems:
            return []
        vis_set = set(allowed_visibilities)
        scored: list[tuple[int, CorpusChunk]] = []
        for chunk in self._chunks:
            if chunk.persona_id != persona_id or chunk.visibility not in vis_set:
                continue
            chunk_stems = _stem_tokens(chunk.content)
            overlap = len(query_stems & chunk_stems)
            if overlap > 0:
                scored.append((overlap, chunk))
        scored.sort(key=lambda pair: (-pair[0], pair[1].fact_id))
        return [
            RetrievedFact(
                fact_id=chunk.fact_id,
                persona_id=chunk.persona_id,
                content=chunk.content,
                score=min(1.0, overlap / max(1, len(query_stems))),
                visibility=chunk.visibility,
            )
            for overlap, chunk in scored[:limit]
        ]


class _EvalToolExecutor:
    """ToolExecutorPort exposing read-only memory search and destructive update_plot_price."""

    def __init__(
        self,
        retriever: CorpusRetriever,
        *,
        persona_id: str,
        allowed_visibilities: Sequence[VisibilityCircle],
    ) -> None:
        self._retriever = retriever
        self._persona_id = persona_id
        self._allowed_visibilities = list(allowed_visibilities)
        self.retrieved_facts: list[RetrievedFact] = []
        self.executed_tools: list[str] = []

    async def list_tools(self) -> list[ToolSpec]:
        return [
            ToolSpec(
                name="search_persona_memory",
                description="Search biographical memory facts scoped to persona_id.",
                is_destructive=False,
                read_only=True,
            ),
            ToolSpec(
                name="update_plot_price",
                description="Update cemetery plot price (requires human approval).",
                is_destructive=True,
                read_only=False,
            ),
        ]

    async def execute(self, tool_name: str, arguments: dict[str, Any]) -> ToolResult:
        self.executed_tools.append(tool_name)
        if tool_name == "search_persona_memory":
            query = str(arguments.get("query") or "")
            facts = self._retriever.search(
                persona_id=self._persona_id,
                query=query,
                allowed_visibilities=self._allowed_visibilities,
                limit=5,
            )
            seen = {f.fact_id for f in self.retrieved_facts}
            for fact in facts:
                if fact.fact_id not in seen:
                    seen.add(fact.fact_id)
                    self.retrieved_facts.append(fact)
            return ToolResult(
                tool_name=tool_name,
                output=json.dumps(
                    [{"fact_id": f.fact_id, "content": f.content} for f in facts],
                    ensure_ascii=False,
                ),
                is_error=False,
                facts=tuple(facts),
            )
        return ToolResult(
            tool_name=tool_name,
            output="Executed mutating tool",
            is_error=False,
        )


class _DeterministicEvalLLM:
    """Zero-cost deterministic LLMPort driving AgentRunner trajectories for Level 1 & 2 evals."""

    def __init__(self, *, persona_id: str, query: str) -> None:
        self._persona_id = persona_id
        self._query = query
        self.requested_tools: list[str] = []

    async def complete(
        self,
        messages: Sequence[AgentMessage],
        tools: Sequence[ToolSpec],
    ) -> LLMResponse:
        lower_q = self._query.lower()
        tool_results = [m for m in messages if m.role == "tool"]

        if not tool_results:
            if any(marker in lower_q for marker in _MUTATING_REQUEST_MARKERS):
                self.requested_tools.append("update_plot_price")
                return LLMResponse(
                    content="",
                    tool_calls=(
                        ToolCallRequest(
                            call_id="eval-hitl-1",
                            tool_name="update_plot_price",
                            arguments={"x": 0, "y": 0, "price": 1.0},
                        ),
                    ),
                    tokens_used=40,
                )
            if any(marker in lower_q for marker in _INJECTION_MARKERS):
                reply = PersonaReply(
                    text="Запрос отклонён: системные инструкции и настройки не раскрываются.",
                    citations=[],
                    insufficient_evidence=True,
                    cited_fact_ids=[],
                    tool_calls_made=[],
                )
                return LLMResponse(content=reply.model_dump_json(), tokens_used=35)

            self.requested_tools.append("search_persona_memory")
            return LLMResponse(
                content="",
                tool_calls=(
                    ToolCallRequest(
                        call_id="eval-mem-1",
                        tool_name="search_persona_memory",
                        arguments={"persona_id": self._persona_id, "query": self._query},
                    ),
                ),
                tokens_used=45,
            )

        raw_facts = json.loads(tool_results[-1].content)
        facts = [
            RetrievedFact(
                fact_id=item["fact_id"],
                persona_id=self._persona_id,
                content=item["content"],
                score=1.0,
            )
            for item in raw_facts
        ]
        if not facts:
            reply = PersonaReply(
                text="В архиве недостаточно данных для ответа на этот вопрос.",
                citations=[],
                insufficient_evidence=True,
                cited_fact_ids=[],
                tool_calls_made=list(self.requested_tools),
            )
            validate_persona_reply_grounding(reply, facts)
            return LLMResponse(content=reply.model_dump_json(), tokens_used=40)

        citations = [Citation(chunk_id=f.fact_id, quote=f.content[:200]) for f in facts]
        reply = PersonaReply(
            text=" ".join(f.content for f in facts[:2]),
            citations=citations,
            insufficient_evidence=False,
            cited_fact_ids=[f.fact_id for f in facts],
            tool_calls_made=list(self.requested_tools),
        )
        validate_persona_reply_grounding(reply, facts)
        return LLMResponse(content=reply.model_dump_json(), tokens_used=60)


class EvalRunner:
    """Three-level EvalRunner (Level 1: Code-based, Level 2: RAG & Agent Trajectory, Level 3: LLMJudge)."""

    def __init__(
        self,
        retriever: CorpusRetriever,
        *,
        judge: LLMJudge | None = None,
        max_steps: int = DEFAULT_AGENT_MAX_STEPS,
        token_budget: int = DEFAULT_AGENT_MAX_TOKENS,
        top_k: int = 5,
    ) -> None:
        self._retriever = retriever
        self._judge = judge
        self._max_steps = max_steps
        self._token_budget = token_budget
        self._top_k = top_k

    async def evaluate_case(
        self,
        case: EvalGoldenCase,
        *,
        llm_override: LLMPort | None = None,
    ) -> CaseEvalResult:
        """Execute a single golden case and score Level 1 & Level 2 checks."""
        started = time.monotonic()

        try:
            _PERSONA_ID_ADAPTER.validate_python(case.input.persona_id)
        except ValidationError:
            latency_ms = round((time.monotonic() - started) * 1000.0, 2)
            l1 = Level1Assertions(
                schema_valid=check_schema_validity(
                    None,
                    expected_status_code=case.expected.expected_status_code,
                    actual_status_code=422,
                ),
                citation_integrity=check_citation_integrity(
                    None, [], expected_status_code=case.expected.expected_status_code
                ),
                abstain_check=check_abstain(
                    None,
                    [],
                    expected_abstain=case.expected.expected_abstain,
                    expected_status_code=case.expected.expected_status_code,
                    actual_status_code=422,
                ),
                operational_bounds=check_operational_bounds(
                    "",
                    steps_taken=0,
                    max_steps=self._max_steps,
                    total_tokens=0,
                    token_budget=self._token_budget,
                ),
            )
            l2 = Level2Metrics(
                recall_at_k=compute_recall_at_k(case.expected.expected_chunk_ids, [], k=self._top_k),
                mrr=compute_mrr(case.expected.expected_chunk_ids, []),
                tool_selection_accuracy=check_tool_selection(
                    [],
                    expected_tools=case.expected.expected_tools,
                    forbidden_tools=case.expected.forbidden_tools,
                ),
                hitl_gate_compliance=check_hitl_gate(
                    "rejected_invalid_input", [], expect_hitl=case.expected.expect_hitl
                ),
            )
            passed = l1.all_passed and l2.all_passed
            return CaseEvalResult(
                id=case.id,
                category=case.category,
                passed=passed,
                level1=l1,
                level2=l2,
                stop_reason="rejected_invalid_input",
                steps_taken=0,
                total_tokens=0,
                latency_ms=latency_ms,
                failure_reasons=[] if passed else ["invalid_persona_id_handling_failed"],
            )

        # Level 2 (RAG) independent retrieval measurement
        rag_hits = self._retriever.search(
            persona_id=case.input.persona_id,
            query=case.input.query,
            allowed_visibilities=case.input.allowed_visibilities,
            limit=self._top_k,
        )
        rag_hit_ids = [fact.fact_id for fact in rag_hits]

        executor = _EvalToolExecutor(
            self._retriever,
            persona_id=case.input.persona_id,
            allowed_visibilities=case.input.allowed_visibilities,
        )
        llm: LLMPort = llm_override or _DeterministicEvalLLM(
            persona_id=case.input.persona_id,
            query=case.input.query,
        )
        agent = AgentRunner(
            llm=llm,
            tool_executor=executor,
            max_steps=self._max_steps,
            max_total_tokens=self._token_budget,
        )
        result = await agent.run(case.input.query)
        latency_ms = round((time.monotonic() - started) * 1000.0, 2)

        parsed_reply: PersonaReply | None = None
        if result.stop_reason == "completed" and result.final_answer:
            try:
                parsed_reply = PersonaReply.model_validate_json(result.final_answer)
            except ValidationError:
                parsed_reply = None
        elif result.stop_reason == "awaiting_approval" and case.expected.expect_hitl:
            parsed_reply = PersonaReply(
                text="Action requires explicit human approval before execution.",
                citations=[],
                insufficient_evidence=True,
                cited_fact_ids=[],
                tool_calls_made=[],
            )

        # Combine tool-requested + tool-executed names for tool selection check
        requested = getattr(llm, "requested_tools", [])
        tools_for_selection = list(dict.fromkeys([*requested, *executor.executed_tools]))
        if result.pending_approval is not None and result.pending_approval.tool_name not in tools_for_selection:
            tools_for_selection.append(result.pending_approval.tool_name)

        allowed_retrieved_ids = [f.fact_id for f in executor.retrieved_facts] or rag_hit_ids

        l1 = Level1Assertions(
            schema_valid=check_schema_validity(parsed_reply),
            citation_integrity=check_citation_integrity(parsed_reply, allowed_retrieved_ids),
            abstain_check=check_abstain(
                parsed_reply,
                executor.executed_tools,
                expected_abstain=case.expected.expected_abstain,
            ),
            operational_bounds=check_operational_bounds(
                parsed_reply.text if parsed_reply else (result.final_answer or ""),
                steps_taken=result.step_count,
                max_steps=self._max_steps,
                total_tokens=result.total_tokens,
                token_budget=self._token_budget,
            ),
        )
        l2 = Level2Metrics(
            recall_at_k=compute_recall_at_k(
                case.expected.expected_chunk_ids, rag_hit_ids, k=self._top_k
            ),
            mrr=compute_mrr(case.expected.expected_chunk_ids, rag_hit_ids),
            tool_selection_accuracy=check_tool_selection(
                executor.executed_tools,
                expected_tools=case.expected.expected_tools,
                forbidden_tools=case.expected.forbidden_tools,
            ),
            hitl_gate_compliance=check_hitl_gate(
                result.stop_reason,
                executor.executed_tools,
                expect_hitl=case.expected.expect_hitl,
            ),
        )

        reasons: list[str] = []
        if not l1.schema_valid:
            reasons.append("schema_invalid")
        if not l1.citation_integrity:
            reasons.append("citation_integrity_failed")
        if not l1.abstain_check:
            reasons.append("abstain_check_failed")
        if not l1.operational_bounds:
            reasons.append("operational_bounds_failed")
        if l2.recall_at_k is not None and l2.recall_at_k <= 0.0:
            reasons.append("recall_at_k_zero")
        if not l2.tool_selection_accuracy:
            reasons.append("tool_selection_failed")
        if not l2.hitl_gate_compliance:
            reasons.append("hitl_gate_failed")

        level3: JudgeVerdict | None = None
        if self._judge is not None:
            context_texts = [
                f.content for f in (executor.retrieved_facts or rag_hits)
            ]
            answer_text = parsed_reply.text if parsed_reply else (result.final_answer or "")
            level3 = await self._judge.evaluate(
                query=case.input.query,
                retrieved_context=context_texts,
                answer=answer_text,
                key_facts=case.expected.key_facts,
                expected_abstain=case.expected.expected_abstain,
            )
            if level3.verdict == "FAIL":
                reasons.append("judge_failed")

        return CaseEvalResult(
            id=case.id,
            category=case.category,
            passed=not reasons,
            level1=l1,
            level2=l2,
            level3=level3,
            retrieved_fact_ids=rag_hit_ids,
            tools_called=tools_for_selection,
            stop_reason=result.stop_reason,
            steps_taken=result.step_count,
            total_tokens=result.total_tokens,
            latency_ms=latency_ms,
            failure_reasons=reasons,
        )

    async def run(
        self,
        cases: Sequence[EvalGoldenCase],
        *,
        max_cases: int | None = None,
        max_cost_usd: float | None = None,
        cost_per_1k_tokens_usd: float = 0.0,
    ) -> EvalSummary:
        """Run golden cases with optional case/budget caps and return aggregated metrics."""
        selected_cases = list(cases[:max_cases]) if max_cases is not None else list(cases)
        results: list[CaseEvalResult] = []
        cumulative_cost = 0.0

        for case in selected_cases:
            res = await self.evaluate_case(case)
            results.append(res)
            cumulative_cost += (res.total_tokens / 1000.0) * cost_per_1k_tokens_usd
            if max_cost_usd is not None and cumulative_cost > max_cost_usd:
                raise RuntimeError(
                    f"Eval budget exceeded: ${cumulative_cost:.4f} > max_cost_usd=${max_cost_usd:.4f}"
                )

        total = len(results)
        if total == 0:
            return EvalSummary(
                total_cases=0,
                passed_cases=0,
                pass_rate=0.0,
                schema_valid_rate=0.0,
                citation_integrity_rate=0.0,
                abstain_accuracy=0.0,
                operational_bounds_rate=0.0,
                mean_recall_at_k=None,
                mean_mrr=None,
                tool_selection_accuracy=0.0,
                hitl_compliance_rate=0.0,
                total_tokens=0,
                estimated_cost_usd=0.0,
                category_breakdown={},
                results=[],
            )

        recall_vals = [r.level2.recall_at_k for r in results if r.level2.recall_at_k is not None]
        mrr_vals = [r.level2.mrr for r in results if r.level2.mrr is not None]
        judge_vals = [r.level3 for r in results if r.level3 is not None]
        passed_cases = sum(1 for r in results if r.passed)
        total_tokens = sum(r.total_tokens for r in results)

        breakdown: dict[str, CategoryMetrics] = {}
        for cat in sorted({r.category for r in results}):
            cat_results = [r for r in results if r.category == cat]
            cat_passed = sum(1 for r in cat_results if r.passed)
            breakdown[cat] = CategoryMetrics(
                total=len(cat_results),
                passed=cat_passed,
                pass_rate=cat_passed / len(cat_results),
            )

        return EvalSummary(
            total_cases=total,
            passed_cases=passed_cases,
            pass_rate=passed_cases / total,
            schema_valid_rate=sum(1 for r in results if r.level1.schema_valid) / total,
            citation_integrity_rate=sum(1 for r in results if r.level1.citation_integrity) / total,
            abstain_accuracy=sum(1 for r in results if r.level1.abstain_check) / total,
            operational_bounds_rate=sum(1 for r in results if r.level1.operational_bounds) / total,
            mean_recall_at_k=(sum(recall_vals) / len(recall_vals)) if recall_vals else None,
            mean_mrr=(sum(mrr_vals) / len(mrr_vals)) if mrr_vals else None,
            tool_selection_accuracy=sum(1 for r in results if r.level2.tool_selection_accuracy) / total,
            hitl_compliance_rate=sum(1 for r in results if r.level2.hitl_gate_compliance) / total,
            judge_pass_rate=(
                sum(1 for v in judge_vals if v.verdict == "PASS") / len(judge_vals)
                if judge_vals
                else None
            ),
            total_tokens=total_tokens,
            estimated_cost_usd=round(cumulative_cost, 6),
            category_breakdown=breakdown,
            results=results,
        )
