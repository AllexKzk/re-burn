from app.personas.application import PersonaProfile, PersonaReaction, PersonaReply
from app.personas.domain import RedactedChunk, RetrievedFact


class FakePersonaExtractorAdapter:
    """Deterministic in-memory extractor adapter for offline tests."""

    def __init__(self, tone: str = "warm") -> None:
        self._tone = tone

    async def extract_profile(self, chunks: list[RedactedChunk]) -> PersonaProfile:
        speakers = sorted({chunk.speaker for chunk in chunks if chunk.speaker})
        notes = [f"Observed speakers: {', '.join(speakers)}"] if speakers else ["neutral vocabulary"]
        return PersonaProfile(
            tone=self._tone,
            vocabulary_notes=notes,
            boundaries=["Stay grounded in retrieved facts"],
        )


class FakeEmbeddingAdapter:
    """Deterministic in-memory embedding adapter for offline tests."""

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [[float(len(text)), 1.0, 0.0] for text in texts]


class FakePersonaChatAdapter:
    """Deterministic in-memory chat adapter for offline tests."""

    async def generate_reply(
        self,
        profile: PersonaProfile,
        facts: list[RetrievedFact],
        user_message: str,
    ) -> PersonaReply:
        cited_ids = [fact.fact_id for fact in facts]
        summary = facts[0].content if facts else "No biographical facts provided."
        return PersonaReply(
            text=f"[{profile.tone}] {summary} (re: {user_message})",
            cited_fact_ids=cited_ids,
            tool_calls_made=[],
        )


class FakeJudgeEvaluatorAdapter:
    """Deterministic in-memory judge evaluator for offline tests."""

    async def evaluate_reply(
        self,
        profile: PersonaProfile,
        facts: list[RetrievedFact],
        user_message: str,
        reply: PersonaReply,
    ) -> float:
        if not profile.tone or not user_message:
            return 0.0
        if facts and not reply.cited_fact_ids:
            return 0.0
        return 1.0


def _token_overlap_score(query: str, text: str) -> int:
    """Count distinct case-insensitive query tokens present in text."""
    tokens = {tok for tok in query.lower().split() if tok}
    haystack = text.lower()
    return sum(1 for tok in tokens if tok in haystack)


class FakePersonaMemoryAdapter:
    """Deterministic in-memory biographical memory adapter for offline tests."""

    def __init__(self, facts: list[RetrievedFact] | None = None) -> None:
        self._facts = list(facts or [])

    async def search_persona_memory(
        self,
        persona_id: str,
        query: str,
        limit: int,
    ) -> list[RetrievedFact]:
        scoped = [fact for fact in self._facts if fact.persona_id == persona_id]
        scored = [
            (_token_overlap_score(query, fact.content), fact)
            for fact in scoped
        ]
        matched = [(overlap, fact) for overlap, fact in scored if overlap > 0]
        matched.sort(key=lambda pair: (-pair[0], -pair[1].score, pair[1].fact_id))
        return [fact for _, fact in matched[:limit]]


class FakePersonaReactionsAdapter:
    """Deterministic in-memory behavioral reaction adapter for offline tests."""

    def __init__(self, reactions: list[PersonaReaction] | None = None) -> None:
        self._reactions = list(reactions or [])

    async def search_persona_reactions(
        self,
        persona_id: str,
        situation: str,
        limit: int,
    ) -> list[PersonaReaction]:
        scoped = [item for item in self._reactions if item.persona_id == persona_id]
        scored = [
            (_token_overlap_score(situation, f"{item.situation} {item.reaction}"), item)
            for item in scoped
        ]
        matched = [(overlap, item) for overlap, item in scored if overlap > 0]
        matched.sort(key=lambda pair: (-pair[0], pair[1].reaction_id))
        return [item for _, item in matched[:limit]]
