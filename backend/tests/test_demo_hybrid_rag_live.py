import asyncio
import json
from pathlib import Path

from app.personas.domain import parse_telegram_export, scrub_pii
from app.personas.infrastructure import (
    FakeEmbeddingAdapter,
    FakePersonaChatAdapter,
    FakeRetrieverAdapter,
)
from scripts.demo_hybrid_rag_live import run_hybrid_rag_demo


def test_telegram_fixture_parses_cleanly_with_zero_pii() -> None:
    fixture_path = Path(__file__).parent / "fixtures" / "telegram_persona_export.json"
    raw_bytes = fixture_path.read_bytes()
    payload = json.loads(raw_bytes)

    public_archive = parse_telegram_export(
        raw_bytes,
        persona_id="mikhail-voronov",
        visibility="public",
    )
    assert public_archive.persona_id == "mikhail-voronov"
    assert public_archive.visibility == "public"
    joined_public = "\n".join(msg.text for msg in public_archive.messages)
    assert "KRONOS-47" in joined_public
    assert "Revox-B77" in joined_public

    family_archive = parse_telegram_export(
        payload["circle_archives"]["family"],
        persona_id="mikhail-voronov",
        visibility="family",
    )
    assert family_archive.visibility == "family"
    assert any("SN-8841-KZ" in msg.text for msg in family_archive.messages)

    colleagues_archive = parse_telegram_export(
        payload["circle_archives"]["colleagues"],
        persona_id="mikhail-voronov",
        visibility="colleagues",
    )
    assert colleagues_archive.visibility == "colleagues"

    distractor_archive = parse_telegram_export(
        payload["distractor_archives"]["elena-rostova"]["public"],
        persona_id="elena-rostova",
        visibility="public",
    )
    assert distractor_archive.persona_id == "elena-rostova"

    for archive in (public_archive, family_archive, colleagues_archive, distractor_archive):
        assert len(archive.messages) >= 2
        for msg in archive.messages:
            assert scrub_pii(msg.text) == msg.text
            assert scrub_pii(msg.speaker) == msg.speaker


def test_demo_hybrid_rag_live_runs_end_to_end_offline() -> None:
    fixture_path = Path(__file__).parent / "fixtures" / "telegram_persona_export.json"
    embedder = FakeEmbeddingAdapter()
    retriever = FakeRetrieverAdapter()
    chat_adapter = FakePersonaChatAdapter()

    async def run() -> None:
        result = await run_hybrid_rag_demo(
            archive_path=fixture_path,
            embedder=embedder,
            retriever=retriever,
            chat_adapter=chat_adapter,
        )
        assert len(result.indexed_summaries) >= 4
        assert result.hybrid_hits
        assert all(hit.persona_id == "mikhail-voronov" for hit in result.hybrid_hits)
        assert all(hit.visibility == "public" for hit in result.hybrid_hits)
        assert any("KRONOS-47" in hit.content for hit in result.hybrid_hits)

        assert all(hit.visibility != "family" for hit in result.family_isolated_hits)
        assert any(
            hit.visibility == "family" and "SN-8841-KZ" in hit.content
            for hit in result.family_allowed_hits
        )

        assert result.grounded_reply.insufficient_evidence is False
        assert len(result.grounded_reply.citations) >= 1
        allowed_ids = {hit.fact_id for hit in result.hybrid_hits}
        assert {c.chunk_id for c in result.grounded_reply.citations} <= allowed_ids

        assert result.abstention_reply.insufficient_evidence is True
        assert result.abstention_reply.citations == []
        assert "KRONOS-47" in result.markdown
        assert "insufficient_evidence=True" in result.markdown

    asyncio.run(run())
