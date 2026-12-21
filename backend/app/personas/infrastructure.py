import math
from collections.abc import Sequence

from app.personas.application import (
    Citation,
    PersonaProfile,
    PersonaReaction,
    PersonaReply,
    validate_persona_reply_grounding,
)
from app.personas.domain import (
    HybridSearchQuery,
    IndexedFactDocument,
    RankedFactCandidate,
    RedactedChunk,
    RetrievedFact,
    VisibilityCircle,
    fuse_hybrid_rankings,
    neutralize_untrusted_text,
    scrub_pii,
)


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

    def __init__(self, *, simulated_hallucinated_chunk_id: str | None = None) -> None:
        self._simulated_hallucinated_chunk_id = simulated_hallucinated_chunk_id

    async def generate_reply(
        self,
        profile: PersonaProfile,
        facts: list[RetrievedFact],
        user_message: str,
    ) -> PersonaReply:
        if self._simulated_hallucinated_chunk_id is not None:
            reply = PersonaReply(
                text=f"[{profile.tone}] Simulated reply (re: {user_message})",
                citations=[
                    Citation(
                        chunk_id=self._simulated_hallucinated_chunk_id,
                        quote="Simulated ungrounded quote",
                    )
                ],
                insufficient_evidence=False,
                tool_calls_made=[],
            )
            return validate_persona_reply_grounding(reply, facts)

        if not facts:
            reply = PersonaReply(
                text=f"[{profile.tone}] No biographical facts provided. (re: {user_message})",
                citations=[],
                insufficient_evidence=True,
                cited_fact_ids=[],
                tool_calls_made=[],
            )
            return validate_persona_reply_grounding(reply, facts)

        citations = [
            Citation(chunk_id=fact.fact_id, quote=fact.content[:200])
            for fact in facts
        ]
        reply = PersonaReply(
            text=f"[{profile.tone}] {facts[0].content} (re: {user_message})",
            citations=citations,
            insufficient_evidence=False,
            tool_calls_made=[],
        )
        return validate_persona_reply_grounding(reply, facts)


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
        try:
            validate_persona_reply_grounding(reply, facts)
        except ValueError:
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


def _cosine_similarity(left: Sequence[float], right: Sequence[float]) -> float:
    """Compute cosine similarity for equal-length vectors, returning 0.0 on zero norm."""
    if len(left) != len(right):
        raise ValueError(f"Embedding dimension mismatch: {len(left)} != {len(right)}")
    dot = sum(a * b for a, b in zip(left, right, strict=True))
    norm_l = math.sqrt(sum(a * a for a in left))
    norm_r = math.sqrt(sum(b * b for b in right))
    if norm_l == 0.0 or norm_r == 0.0:
        return 0.0
    return dot / (norm_l * norm_r)


def _to_ranked_candidates(docs: Sequence[IndexedFactDocument]) -> list[RankedFactCandidate]:
    """Convert ordered documents into 1-based RRF candidates."""
    return [
        RankedFactCandidate(
            fact_id=doc.fact_id,
            persona_id=doc.persona_id,
            content=doc.content,
            rank=idx,
            visibility=doc.visibility,
        )
        for idx, doc in enumerate(docs, start=1)
    ]


class FakeRetrieverAdapter:
    """Deterministic in-memory Hybrid RAG adapter for offline tests."""

    def __init__(self) -> None:
        self._docs: dict[tuple[str, str], IndexedFactDocument] = {}

    async def get_indexed_hashes(
        self,
        persona_id: str,
        visibility: VisibilityCircle | None = None,
    ) -> dict[str, str]:
        return {
            doc.fact_id: doc.content_hash
            for doc in self._docs.values()
            if doc.persona_id == persona_id
            and (visibility is None or doc.visibility == visibility)
        }

    async def index_facts(self, facts: list[IndexedFactDocument]) -> None:
        for fact in facts:
            cleaned = IndexedFactDocument(
                fact_id=fact.fact_id,
                persona_id=fact.persona_id,
                content=neutralize_untrusted_text(scrub_pii(fact.content)),
                embedding=fact.embedding,
                content_hash=fact.content_hash,
                visibility=fact.visibility,
            )
            self._docs[(cleaned.persona_id, cleaned.fact_id)] = cleaned

    async def delete_stale_facts(
        self,
        persona_id: str,
        active_fact_ids: Sequence[str],
        visibility: VisibilityCircle | None = None,
    ) -> int:
        active = set(active_fact_ids)
        stale_keys = [
            key
            for key, doc in self._docs.items()
            if doc.persona_id == persona_id
            and (visibility is None or doc.visibility == visibility)
            and doc.fact_id not in active
        ]
        for key in stale_keys:
            del self._docs[key]
        return len(stale_keys)

    async def search_hybrid(
        self,
        query: HybridSearchQuery,
        query_embedding: Sequence[float],
    ) -> list[RetrievedFact]:
        allowed_visibilities = set(query.allowed_visibilities)
        scoped = [
            doc
            for doc in self._docs.values()
            if doc.persona_id == query.persona_id and doc.visibility in allowed_visibilities
        ]
        if not scoped:
            return []

        candidate_limit = max(query.limit * 4, 20)
        vector_sorted = sorted(
            scoped,
            key=lambda doc: (-_cosine_similarity(query_embedding, doc.embedding), doc.fact_id),
        )[:candidate_limit]
        vector_candidates = _to_ranked_candidates(vector_sorted)

        fts_scored = [
            (_token_overlap_score(query.query_text, doc.content), doc)
            for doc in scoped
        ]
        fts_sorted = sorted(
            [(overlap, doc) for overlap, doc in fts_scored if overlap > 0],
            key=lambda pair: (-pair[0], pair[1].fact_id),
        )[:candidate_limit]
        fts_candidates = _to_ranked_candidates([doc for _, doc in fts_sorted])

        return fuse_hybrid_rankings(
            persona_id=query.persona_id,
            vector_candidates=vector_candidates,
            fts_candidates=fts_candidates,
            limit=query.limit,
            rrf_k=query.rrf_k,
        )
