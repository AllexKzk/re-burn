import asyncio

from app.personas.application import (
    EmbeddingPort,
    JudgeEvaluatorPort,
    PersonaChatPort,
    PersonaExtractorPort,
    PersonaProfile,
    PersonaReply,
)
from app.personas.domain import RedactedChunk, RetrievedFact
from app.personas.infrastructure import (
    FakeEmbeddingAdapter,
    FakeJudgeEvaluatorAdapter,
    FakePersonaChatAdapter,
    FakePersonaExtractorAdapter,
)


def test_fake_adapters_satisfy_persona_ports() -> None:
    extractor: PersonaExtractorPort = FakePersonaExtractorAdapter(tone="gentle")
    embedder: EmbeddingPort = FakeEmbeddingAdapter()
    chat: PersonaChatPort = FakePersonaChatAdapter()
    judge: JudgeEvaluatorPort = FakeJudgeEvaluatorAdapter()

    chunks = [RedactedChunk(chunk_id="c1", persona_id="alice", speaker="Alice", text="Hello")]
    facts = [RetrievedFact(fact_id="f1", persona_id="alice", content="Loves tea", score=0.9)]

    async def run_pipeline() -> tuple[PersonaProfile, list[list[float]], PersonaReply, float]:
        profile = await extractor.extract_profile(chunks)
        vectors = await embedder.embed_texts([c.text for c in chunks])
        reply = await chat.generate_reply(profile, facts, "What do you like?")
        score = await judge.evaluate_reply(profile, facts, "What do you like?", reply)
        return profile, vectors, reply, score

    profile, vectors, reply, score = asyncio.run(run_pipeline())

    assert profile.tone == "gentle"
    assert vectors == [[5.0, 1.0, 0.0]]
    assert reply.cited_fact_ids == ["f1"]
    assert "Loves tea" in reply.text
    assert score == 1.0
