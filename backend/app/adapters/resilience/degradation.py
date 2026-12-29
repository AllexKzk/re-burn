from collections.abc import Sequence

from app.personas.application import Citation, PersonaReply
from app.personas.domain import RetrievedFact


def build_degraded_rag_reply(
    facts: Sequence[RetrievedFact],
    *,
    reason: str = "LLM providers are temporarily unavailable",
) -> PersonaReply:
    """Build an honest degraded PersonaReply returning retrieved RAG chunks when all LLMs fail."""
    if not facts:
        return PersonaReply(
            text=f"[degraded] {reason}. Подтверждённых фрагментов архива не найдено.",
            citations=[],
            insufficient_evidence=True,
            cited_fact_ids=[],
            tool_calls_made=[],
        )

    excerpts = "\n".join(f"- [{fact.fact_id}] {fact.content}" for fact in facts[:5])
    citations = [
        Citation(chunk_id=fact.fact_id, quote=fact.content[:200])
        for fact in facts[:5]
    ]
    return PersonaReply(
        text=(
            f"[degraded] {reason}. Показаны найденные фрагменты архива без генерации:\n"
            f"{excerpts}"
        ),
        citations=citations,
        insufficient_evidence=False,
        cited_fact_ids=[fact.fact_id for fact in facts[:5]],
        tool_calls_made=[],
    )
