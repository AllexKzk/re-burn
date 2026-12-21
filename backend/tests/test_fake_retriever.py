import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from app.personas.application import PersonaArchiveIndexer, RetrieverPort
from app.personas.domain import (
    ArchiveIngestInput,
    HybridSearchQuery,
    IndexedFactDocument,
    RankedFactCandidate,
    RawChatMessage,
    fuse_hybrid_rankings,
)
from app.personas.infrastructure import FakeEmbeddingAdapter, FakeRetrieverAdapter


def test_fake_retriever_adapter_satisfies_port_and_isolates_personas() -> None:
    adapter: RetrieverPort = FakeRetrieverAdapter()

    async def run() -> None:
        await adapter.index_facts(
            [
                IndexedFactDocument(
                    fact_id="f1",
                    persona_id="p1",
                    content="Email me at user@example.com about jazz piano",
                    embedding=(1.0, 0.0, 0.0),
                ),
                IndexedFactDocument(
                    fact_id="f2",
                    persona_id="p2",
                    content="jazz piano secret",
                    embedding=(1.0, 0.0, 0.0),
                ),
            ]
        )
        results = await adapter.search_hybrid(
            HybridSearchQuery(persona_id="p1", query_text="jazz piano", limit=5),
            query_embedding=(1.0, 0.0, 0.0),
        )
        assert len(results) == 1
        assert results[0].fact_id == "f1"
        assert results[0].persona_id == "p1"
        assert "user@example.com" not in results[0].content
        assert "[REDACTED_EMAIL]" in results[0].content

    asyncio.run(run())


def test_fake_retriever_multi_circle_idempotency_updates_and_stale_pruning() -> None:
    retriever = FakeRetrieverAdapter()
    indexer = PersonaArchiveIndexer(embedder=FakeEmbeddingAdapter(), retriever=retriever)
    t0 = datetime(2025, 5, 1, 18, 0, tzinfo=UTC)

    public_v1 = ArchiveIngestInput(
        persona_id="p1",
        visibility="public",
        messages=[RawChatMessage(message_id="m1", speaker="Alex", text="Public bio", timestamp=t0)],
    )
    family_v1 = ArchiveIngestInput(
        persona_id="p1",
        visibility="family",
        messages=[
            RawChatMessage(message_id="m1", speaker="Alex", text="Family dinner", timestamp=t0),
            RawChatMessage(
                message_id="m2",
                speaker="Alex",
                text="Grandma recipe",
                timestamp=t0 + timedelta(minutes=45),
            ),
        ],
    )

    async def run() -> None:
        r_pub = await indexer.index_archive(public_v1)
        r_fam = await indexer.index_archive(family_v1)
        assert r_pub.indexed_chunks == 1
        assert r_fam.indexed_chunks == 2

        pub_hashes = await retriever.get_indexed_hashes("p1", visibility="public")
        fam_hashes = await retriever.get_indexed_hashes("p1", visibility="family")
        all_hashes = await retriever.get_indexed_hashes("p1")
        assert len(pub_hashes) == 1
        assert len(fam_hashes) == 2
        assert len(all_hashes) == 3

        # Re-indexing identical archives adds zero duplicate chunks
        r_fam_repeat = await indexer.index_archive(family_v1)
        assert r_fam_repeat.indexed_chunks == 0
        assert r_fam_repeat.skipped_unchanged == 2
        assert r_fam_repeat.deleted_stale == 0
        assert len(await retriever.get_indexed_hashes("p1")) == 3

        # Text edit updates chunk in place; sibling public circle remains intact
        family_v2 = ArchiveIngestInput(
            persona_id="p1",
            visibility="family",
            messages=[
                RawChatMessage(message_id="m1", speaker="Alex", text="Family brunch", timestamp=t0),
                RawChatMessage(
                    message_id="m2",
                    speaker="Alex",
                    text="Grandma recipe",
                    timestamp=t0 + timedelta(minutes=45),
                ),
            ],
        )
        r_fam_edit = await indexer.index_archive(family_v2)
        assert r_fam_edit.indexed_chunks == 1
        assert r_fam_edit.skipped_unchanged == 1
        assert r_fam_edit.deleted_stale == 0
        assert await retriever.get_indexed_hashes("p1", visibility="public") == pub_hashes

        # Visibility move (m2 moved to colleagues) + removal from family prunes only family stale chunk
        colleagues_v1 = ArchiveIngestInput(
            persona_id="p1",
            visibility="colleagues",
            messages=[
                RawChatMessage(
                    message_id="m2",
                    speaker="Alex",
                    text="Grandma recipe",
                    timestamp=t0 + timedelta(minutes=45),
                )
            ],
        )
        await indexer.index_archive(colleagues_v1)
        family_v3 = ArchiveIngestInput(
            persona_id="p1",
            visibility="family",
            messages=[RawChatMessage(message_id="m1", speaker="Alex", text="Family brunch", timestamp=t0)],
        )
        r_fam_prune = await indexer.index_archive(family_v3)
        assert r_fam_prune.indexed_chunks == 0
        assert r_fam_prune.skipped_unchanged == 1
        assert r_fam_prune.deleted_stale == 1
        assert len(await retriever.get_indexed_hashes("p1", visibility="family")) == 1
        assert len(await retriever.get_indexed_hashes("p1", visibility="public")) == 1
        assert len(await retriever.get_indexed_hashes("p1", visibility="colleagues")) == 1

    asyncio.run(run())


def test_fake_retriever_enforces_persona_and_visibility_prefilters_before_limit() -> None:
    adapter = FakeRetrieverAdapter()
    distractors = [
        IndexedFactDocument(
            fact_id=f"a-fam-{idx:02d}",
            persona_id="A",
            content="KRONOS-47 secret family note",
            embedding=(1.0, 0.0, 0.0),
            visibility="family" if idx % 2 == 0 else "colleagues",
        )
        for idx in range(25)
    ]
    docs = [
        *distractors,
        IndexedFactDocument(
            fact_id="b-closer",
            persona_id="B",
            content="KRONOS-47 closer vector for persona B",
            embedding=(1.0, 0.0, 0.0),
            visibility="public",
        ),
        IndexedFactDocument(
            fact_id="a-public-target",
            persona_id="A",
            content="KRONOS-47 public note",
            embedding=(0.6, 0.8, 0.0),
            visibility="public",
        ),
        IndexedFactDocument(
            fact_id="a-friends-target",
            persona_id="A",
            content="KRONOS-47 friends note",
            embedding=(0.5, 0.866, 0.0),
            visibility="friends",
        ),
    ]

    async def run() -> None:
        await adapter.index_facts(docs)

        public_only = await adapter.search_hybrid(
            HybridSearchQuery(persona_id="A", query_text="KRONOS-47", limit=5),
            query_embedding=(1.0, 0.0, 0.0),
        )
        assert [item.fact_id for item in public_only] == ["a-public-target"]
        assert public_only[0].visibility == "public"
        assert public_only[0].persona_id == "A"

        public_and_friends = await adapter.search_hybrid(
            HybridSearchQuery(
                persona_id="A",
                query_text="KRONOS-47",
                limit=5,
                allowed_visibilities=("public", "friends"),
            ),
            query_embedding=(1.0, 0.0, 0.0),
        )
        assert [item.fact_id for item in public_and_friends] == ["a-friends-target", "a-public-target"]
        assert [item.visibility for item in public_and_friends] == ["friends", "public"]

    asyncio.run(run())


def test_rrf_formula_and_dual_channel_boost_over_single_channel_hits() -> None:
    rrf_k = 60
    fused = fuse_hybrid_rankings(
        persona_id="p1",
        vector_candidates=[
            RankedFactCandidate(fact_id="vec-only", persona_id="p1", content="Vector #1", rank=1),
            RankedFactCandidate(fact_id="both", persona_id="p1", content="Both #2", rank=2),
        ],
        fts_candidates=[
            RankedFactCandidate(fact_id="fts-only", persona_id="p1", content="FTS #1", rank=1),
            RankedFactCandidate(fact_id="both", persona_id="p1", content="Both #2", rank=2),
        ],
        limit=3,
        rrf_k=rrf_k,
    )
    max_possible = 2.0 / (rrf_k + 1)
    expected_both = (1.0 / (rrf_k + 2) + 1.0 / (rrf_k + 2)) / max_possible
    expected_single = (1.0 / (rrf_k + 1)) / max_possible

    assert [item.fact_id for item in fused] == ["both", "fts-only", "vec-only"]
    assert fused[0].score == pytest.approx(expected_both)
    assert fused[1].score == pytest.approx(expected_single)
    assert fused[2].score == pytest.approx(expected_single)
    assert fused[0].score > fused[1].score

    # End-to-end FakeRetrieverAdapter verification of dual-channel boost
    adapter = FakeRetrieverAdapter()

    async def run() -> None:
        await adapter.index_facts(
            [
                IndexedFactDocument(
                    fact_id="doc-vec-only",
                    persona_id="p1",
                    content="Unrelated lexical text",
                    embedding=(1.0, 0.0, 0.0),
                ),
                IndexedFactDocument(
                    fact_id="doc-vec-2",
                    persona_id="p1",
                    content="Another unrelated text",
                    embedding=(0.6, 0.8, 0.0),
                ),
                IndexedFactDocument(
                    fact_id="doc-fts-only",
                    persona_id="p1",
                    content="kronos cello",
                    embedding=(-1.0, 0.0, 0.0),
                ),
                IndexedFactDocument(
                    fact_id="doc-both",
                    persona_id="p1",
                    content="kronos archive",
                    embedding=(0.8, 0.6, 0.0),
                ),
            ]
        )
        results = await adapter.search_hybrid(
            HybridSearchQuery(persona_id="p1", query_text="kronos cello", limit=4, rrf_k=rrf_k),
            query_embedding=(1.0, 0.0, 0.0),
        )
        expected_fts_with_tail_vec = (1.0 / (rrf_k + 4) + 1.0 / (rrf_k + 1)) / max_possible
        assert [item.fact_id for item in results] == ["doc-both", "doc-fts-only", "doc-vec-only", "doc-vec-2"]
        assert results[0].score == pytest.approx(expected_both)
        assert results[1].score == pytest.approx(expected_fts_with_tail_vec)
        assert results[2].score == pytest.approx(expected_single)

    asyncio.run(run())
