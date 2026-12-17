import asyncio

import pytest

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
    assert len(reply.citations) == 1
    assert reply.citations[0].chunk_id == "f1"
    assert reply.insufficient_evidence is False
    assert "Loves tea" in reply.text
    assert score == 1.0


def test_fake_chat_adapter_abstains_on_empty_facts_and_catches_hallucinated_chunk_id() -> None:
    profile = PersonaProfile(
        tone="gentle",
        vocabulary_notes=["calm"],
        boundaries=["Stay grounded"],
    )
    chat = FakePersonaChatAdapter()
    judge = FakeJudgeEvaluatorAdapter()

    abstained = asyncio.run(chat.generate_reply(profile, [], "What is my favorite color?"))
    assert abstained.insufficient_evidence is True
    assert abstained.citations == []
    assert abstained.cited_fact_ids == []
    assert asyncio.run(judge.evaluate_reply(profile, [], "What is my favorite color?", abstained)) == 1.0

    # Judge rejects ungrounded reply when facts are empty
    ungrounded = PersonaReply(text="Blue", insufficient_evidence=False)
    assert asyncio.run(judge.evaluate_reply(profile, [], "What is my favorite color?", ungrounded)) == 0.0

    # Simulated phantom chunk_id hallucination is caught by validate_persona_reply_grounding
    hallucinating_chat = FakePersonaChatAdapter(simulated_hallucinated_chunk_id="f-phantom")
    facts = [RetrievedFact(fact_id="f1", persona_id="alice", content="Loves tea", score=0.9)]
    with pytest.raises(ValueError, match="f-phantom"):
        asyncio.run(hallucinating_chat.generate_reply(profile, facts, "What do you like?"))
