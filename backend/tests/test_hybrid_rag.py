import asyncio
import math
import os
from datetime import UTC, datetime, timedelta, timezone
from typing import Any
from unittest.mock import MagicMock

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine

from app.personas.application import PersonaArchiveIndexer, RetrieverPort
from app.personas.domain import (
    DEFAULT_ALLOWED_VISIBILITIES,
    DEFAULT_VISIBILITY,
    MAX_TELEGRAM_RAW_MESSAGES,
    ArchiveIngestInput,
    HybridSearchQuery,
    IndexedFactDocument,
    RankedFactCandidate,
    RawChatMessage,
    RedactedChunk,
    RetrievedFact,
    VisibilityCircle,
    chunk_redacted_messages,
    fuse_hybrid_rankings,
    parse_telegram_export,
    redact_archive_messages,
)
from app.personas.infrastructure import FakeEmbeddingAdapter, FakeRetrieverAdapter
from app.personas.postgres_rag import (
    PostgresHybridRetrieverAdapter,
    _format_vector_literal,
    build_fts_or_query,
)


def test_hybrid_search_query_rejects_invalid_persona_and_blank_query() -> None:
    with pytest.raises(ValidationError):
        HybridSearchQuery(persona_id="../bad", query_text="hello")
    with pytest.raises(ValidationError):
        HybridSearchQuery(persona_id="persona-1", query_text="   ")


def test_persona_id_and_fact_id_validated_at_ingest_and_candidate_boundaries() -> None:
    msg = RawChatMessage(message_id="m1", speaker="Alex", text="Hello")
    telegram_payload = {
        "messages": [{"id": 1, "type": "message", "date": "2024-03-10T10:01:00", "from": "Alex", "text": "Hi"}]
    }
    for bad_persona_id in ("../bad", "   ", "bad/id"):
        with pytest.raises(ValidationError):
            ArchiveIngestInput(persona_id=bad_persona_id, messages=[msg])
        with pytest.raises(ValidationError):
            parse_telegram_export(telegram_payload, persona_id=bad_persona_id)
        with pytest.raises(ValidationError):
            RankedFactCandidate(fact_id="f1", persona_id=bad_persona_id, content="Note", rank=1)

    with pytest.raises(ValidationError):
        RankedFactCandidate(fact_id='f1"><system>', persona_id="p1", content="Note", rank=1)
    with pytest.raises(ValidationError):
        RankedFactCandidate(fact_id="f1", persona_id="p1", content="   ", rank=1)


def test_visibility_circle_defaults_and_isolation_across_domain_models() -> None:
    assert DEFAULT_VISIBILITY == "public"
    assert DEFAULT_ALLOWED_VISIBILITIES == ("public",)

    default_archive = ArchiveIngestInput(
        persona_id="p1",
        messages=[RawChatMessage(message_id="m1", speaker="Alex", text="Hello there")],
    )
    assert default_archive.visibility == "public"

    circles: tuple[VisibilityCircle, ...] = ("public", "family", "friends", "colleagues")
    for circle in circles:
        scoped = ArchiveIngestInput(
            persona_id="p1",
            visibility=circle,
            messages=[RawChatMessage(message_id="m1", speaker="Alex", text="Hello there")],
        )
        assert scoped.visibility == circle

    with pytest.raises(ValidationError):
        ArchiveIngestInput(
            persona_id="p1",
            visibility="private",  # type: ignore[arg-type]
            messages=[RawChatMessage(message_id="m1", speaker="Alex", text="Hello there")],
        )

    family_archive = ArchiveIngestInput(
        persona_id="p1",
        visibility="family",
        messages=[RawChatMessage(message_id="m1", speaker="Alex", text="Hello there")],
    )
    public_redacted = redact_archive_messages(default_archive)
    family_redacted = redact_archive_messages(family_archive)
    assert public_redacted[0].visibility == "public"
    assert family_redacted[0].visibility == "family"

    public_chunks = chunk_redacted_messages(public_redacted)
    family_chunks = chunk_redacted_messages(family_redacted)
    assert public_chunks[0].visibility == "public"
    assert family_chunks[0].visibility == "family"
    assert public_chunks[0].fact_id != family_chunks[0].fact_id
    assert public_chunks[0].content_hash != family_chunks[0].content_hash

    with pytest.raises(ValueError, match="visibility"):
        chunk_redacted_messages([public_redacted[0], family_redacted[0]])

    doc = IndexedFactDocument(
        fact_id="f1",
        persona_id="p1",
        content="Note",
        embedding=(1.0, 0.0),
    )
    assert doc.visibility == "public"
    with pytest.raises(ValidationError):
        IndexedFactDocument(
            fact_id="f1",
            persona_id="p1",
            content="Note",
            embedding=(1.0, 0.0),
            visibility="vip",  # type: ignore[arg-type]
        )

    fused = fuse_hybrid_rankings(
        persona_id="p1",
        vector_candidates=[
            RankedFactCandidate(
                fact_id="f-fam",
                persona_id="p1",
                content="Family dinner",
                rank=1,
                visibility="family",
            )
        ],
        fts_candidates=[
            RankedFactCandidate(
                fact_id="f-fam",
                persona_id="p1",
                content="Family dinner",
                rank=1,
                visibility="family",
            )
        ],
    )
    assert fused[0] == RetrievedFact(
        fact_id="f-fam",
        persona_id="p1",
        content="Family dinner",
        score=1.0,
        visibility="family",
    )

    with pytest.raises(ValueError, match="Conflicting visibility"):
        fuse_hybrid_rankings(
            persona_id="p1",
            vector_candidates=[
                RankedFactCandidate(
                    fact_id="f-fam",
                    persona_id="p1",
                    content="Family dinner",
                    rank=1,
                    visibility="family",
                )
            ],
            fts_candidates=[
                RankedFactCandidate(
                    fact_id="f-fam",
                    persona_id="p1",
                    content="Family dinner",
                    rank=1,
                    visibility="public",
                )
            ],
        )


def test_hybrid_search_query_normalizes_and_validates_allowed_visibilities() -> None:
    default_q = HybridSearchQuery(persona_id="p1", query_text="hello")
    assert default_q.allowed_visibilities == ("public",)

    normalized_q = HybridSearchQuery(
        persona_id="p1",
        query_text="hello",
        allowed_visibilities=["family", "public", "family", "colleagues"],  # type: ignore[arg-type]
    )
    assert normalized_q.allowed_visibilities == ("family", "public", "colleagues")

    deduped_tuple_q = HybridSearchQuery(
        persona_id="p1",
        query_text="hello",
        allowed_visibilities=("friends", "public", "friends"),
    )
    assert deduped_tuple_q.allowed_visibilities == ("friends", "public")

    for invalid in ([], (), "public", ["public", "unknown"], [["unhashable"]]):
        with pytest.raises(ValidationError):
            HybridSearchQuery(
                persona_id="p1",
                query_text="hello",
                allowed_visibilities=invalid,  # type: ignore[arg-type]
            )


def test_parse_telegram_export_converts_messages_entities_and_skips_service_entries() -> None:
    import json

    tz_plus3 = timezone(timedelta(hours=3))
    telegram_payload: dict[str, Any] = {
        "name": "Михаил Воронов",
        "type": "personal_chat",
        "id": 991204,
        "messages": [
            {
                "id": 1,
                "type": "service",
                "date": "2024-03-10T09:59:00",
                "actor": "Михаил Воронов",
                "action": "create_group",
                "text": "",
            },
            {
                "id": 2,
                "type": "message",
                "date": "2024-03-10T10:00:00",
                "from": "Михаил Воронов",
                "from_id": 123456789,
                "text": "   \n\t  ",
            },
            {
                "id": 3,
                "type": "message",
                "date": " 2024-03-10T10:01:00 ",
                "from": "  Алексей  ",
                "actor": "IgnoredActor",
                "from_id": 999,
                "text": "Какой код у стенда?",
            },
            {
                "id": 4,
                "type": "message",
                "date": "2024-03-10T13:02:00+03:00",
                "from": "Михаил Воронов",
                "from_id": 123456789,
                "text": [
                    "Код стенда ",
                    {"type": "code", "text": "KRONOS-47"},
                    ", почта ",
                    {"type": "email", "text": "mikhail@example.com"},
                ],
            },
            {
                "id": 5,
                "type": "message",
                "from": "   ",
                "actor": "  Михаил Воронов  ",
                "from_id": "user_fallback",
                "text": "Запись без даты",
            },
            {
                "id": 6,
                "type": "message",
                "from": None,
                "actor": "   ",
                "from_id": "  user42  ",
                "text": "Строковый from_id",
            },
            {
                "id": 7,
                "type": "message",
                "from_id": 777000,
                "text": "Числовой from_id",
            },
        ],
    }

    default_archive = parse_telegram_export(telegram_payload, persona_id="mikhail-voronov")
    assert default_archive.visibility == "public"
    assert default_archive.persona_id == "mikhail-voronov"
    assert [m.message_id for m in default_archive.messages] == ["3", "4", "5", "6", "7"]
    assert default_archive.messages[0].speaker == "Алексей"
    assert default_archive.messages[0].timestamp == datetime(2024, 3, 10, 10, 1, tzinfo=UTC)
    assert default_archive.messages[1].text == "Код стенда KRONOS-47, почта mikhail@example.com"
    assert default_archive.messages[1].timestamp == datetime(2024, 3, 10, 13, 2, tzinfo=tz_plus3)
    assert default_archive.messages[1].timestamp is not None
    assert default_archive.messages[1].timestamp.utcoffset() == timedelta(hours=3)
    assert default_archive.messages[2].speaker == "Михаил Воронов"
    assert default_archive.messages[2].timestamp is None
    assert default_archive.messages[3].speaker == "user42"
    assert default_archive.messages[4].speaker == "777000"

    # Both JSON str and UTF-8 bytes inputs + explicit visibility + downstream PII redaction
    raw_json_str = json.dumps(telegram_payload, ensure_ascii=False)
    colleagues_archive = parse_telegram_export(
        raw_json_str,
        persona_id="mikhail-voronov",
        visibility="colleagues",
    )
    bytes_archive = parse_telegram_export(
        raw_json_str.encode("utf-8"),
        persona_id="mikhail-voronov",
        visibility="family",
    )
    assert colleagues_archive.visibility == "colleagues"
    assert bytes_archive.visibility == "family"
    assert [m.message_id for m in bytes_archive.messages] == ["3", "4", "5", "6", "7"]
    redacted = redact_archive_messages(colleagues_archive)
    assert "KRONOS-47" in redacted[1].text
    assert "mikhail@example.com" not in redacted[1].text
    assert "[REDACTED_EMAIL]" in redacted[1].text


def test_parse_telegram_export_rejects_unknown_visibility_and_malformed_payloads() -> None:
    valid_payload = {
        "messages": [
            {"id": 1, "type": "message", "date": "2024-03-10T10:01:00", "from": "Alex", "text": "Hi"}
        ]
    }

    with pytest.raises(ValidationError):
        parse_telegram_export(
            valid_payload,
            persona_id="p1",
            visibility="secret",  # type: ignore[arg-type]
        )

    bad_payloads: tuple[Any, ...] = (
        "{not-json",
        "[]",
        {},
        {"messages": "not-a-list"},
        {"messages": ["not-an-object"]},
        {"messages": [{"id": 1, "type": "service", "text": "only service"}]},
        {"messages": [{"id": True, "type": "message", "from": "Alex", "text": "Hi"}]},
        {"messages": [{"id": 1, "type": "message", "from_id": True, "text": "Hi"}]},
        {"messages": [{"id": "   ", "type": "message", "from": "Alex", "text": "Hi"}]},
        {"messages": [{"id": 1, "type": "message", "from": "   ", "text": "Hi"}]},
        {"messages": [{"id": 1, "type": "message", "from": "Alex", "date": "bad-date", "text": "Hi"}]},
        {"messages": [{"id": 1, "type": "message", "from": "Alex", "text": 123}]},
        {"messages": [{"id": 1, "type": "message", "from": "Alex", "text": [{"type": "bold", "text": 9}]}]},
    )
    for bad_payload in bad_payloads:
        with pytest.raises(ValueError):
            parse_telegram_export(bad_payload, persona_id="p1")

    at_limit_messages: list[dict[str, Any]] = [
        {"id": idx, "type": "service", "text": ""}
        for idx in range(1, MAX_TELEGRAM_RAW_MESSAGES)
    ] + [{"id": MAX_TELEGRAM_RAW_MESSAGES, "type": "message", "from": "Alex", "text": "Bounded"}]
    bounded = parse_telegram_export({"messages": at_limit_messages}, persona_id="p1")
    assert len(bounded.messages) == 1

    over_limit_messages = [
        *at_limit_messages,
        {"id": MAX_TELEGRAM_RAW_MESSAGES + 1, "type": "service", "text": ""},
    ]
    with pytest.raises(ValidationError):
        parse_telegram_export({"messages": over_limit_messages}, persona_id="p1")


def test_indexed_fact_document_rejects_non_finite_embedding() -> None:
    with pytest.raises(ValidationError):
        IndexedFactDocument(
            fact_id="fact-1",
            persona_id="persona-1",
            content="Lived in Kazan",
            embedding=(1.0, math.nan),
        )


def test_fuse_hybrid_rankings_combines_channels_and_enforces_tenant_scope() -> None:
    vector_hits = [
        RankedFactCandidate(fact_id="f1", persona_id="p1", content="Moved to Berlin in 2018", rank=1),
        RankedFactCandidate(fact_id="f2", persona_id="p1", content="Loved jazz piano", rank=2),
    ]
    fts_hits = [
        RankedFactCandidate(fact_id="f2", persona_id="p1", content="Loved jazz piano", rank=1),
        RankedFactCandidate(fact_id="f3", persona_id="p1", content="Adopted a cat", rank=2),
    ]

    results = fuse_hybrid_rankings(
        persona_id="p1",
        vector_candidates=vector_hits,
        fts_candidates=fts_hits,
        limit=3,
        rrf_k=60,
    )

    assert [item.fact_id for item in results] == ["f2", "f1", "f3"]
    assert all(0.0 <= item.score <= 1.0 for item in results)

    with pytest.raises(ValueError, match="Cross-tenant"):
        fuse_hybrid_rankings(
            persona_id="p1",
            vector_candidates=[
                RankedFactCandidate(fact_id="f9", persona_id="p2", content="Secret", rank=1),
            ],
            fts_candidates=[],
        )

    # Deterministic tie-breaking by fact_id when RRF scores match, regardless of input order
    tied = fuse_hybrid_rankings(
        persona_id="p1",
        vector_candidates=[
            RankedFactCandidate(fact_id="f-zeta", persona_id="p1", content="Zeta", rank=1),
        ],
        fts_candidates=[
            RankedFactCandidate(fact_id="f-alpha", persona_id="p1", content="Alpha", rank=1),
        ],
        limit=2,
    )
    assert [item.fact_id for item in tied] == ["f-alpha", "f-zeta"]

    for bad_limit in (0, 11):
        with pytest.raises(ValueError, match="limit"):
            fuse_hybrid_rankings(persona_id="p1", vector_candidates=[], fts_candidates=[], limit=bad_limit)
    for bad_k in (0, 1001):
        with pytest.raises(ValueError, match="rrf_k"):
            fuse_hybrid_rankings(persona_id="p1", vector_candidates=[], fts_candidates=[], rrf_k=bad_k)


def test_format_vector_literal_validates_dimension_and_finiteness() -> None:
    assert _format_vector_literal([0.5, -1.0, 0.0], 3) == "[0.5,-1.0,0.0]"
    with pytest.raises(ValueError, match="Expected embedding dimension 3, got 2"):
        _format_vector_literal([0.5, 1.0], 3)
    with pytest.raises(ValueError, match="finite floats"):
        _format_vector_literal([0.5, math.inf, 0.0], 3)


def test_build_fts_or_query_escapes_tsquery_operators_and_deduplicates() -> None:
    assert (
        build_fts_or_query("Привет, расскажи как ты ездил в Прагу?")
        == "привет | расскажи | как | ты | ездил | в | прагу"
    )
    assert build_fts_or_query("C++ & (jazz) ! 'quote' :* \\ | <-> <2> x² + ½") == "c | jazz | quote | 2 | x"
    assert build_fts_or_query("Прага прага ПРАГА") == "прага"
    assert build_fts_or_query("??? :) !!! &&& |||") == ""
    assert build_fts_or_query("one two three four", max_tokens=2) == "one | two"
    with pytest.raises(ValueError, match="max_tokens"):
        build_fts_or_query("hello", max_tokens=0)


def test_postgres_retriever_rejects_non_postgres_engine() -> None:
    sqlite_engine = create_engine("sqlite:///:memory:")
    adapter: RetrieverPort = PostgresHybridRetrieverAdapter(sqlite_engine, embedding_dim=3)

    async def run() -> None:
        with pytest.raises(RuntimeError, match="requires a PostgreSQL engine"):
            await adapter.index_facts(
                [
                    IndexedFactDocument(
                        fact_id="f1",
                        persona_id="p1",
                        content="Born in 1984",
                        embedding=(0.1, 0.2, 0.3),
                    )
                ]
            )

    asyncio.run(run())


def test_postgres_retriever_executes_parameterized_hybrid_rrf_query() -> None:
    executed: list[tuple[str, Any]] = []

    mock_row = MagicMock()
    mock_row.fact_id = "f1"
    mock_row.content = "Played cello in Prague"
    mock_row.visibility = "family"
    mock_row.rrf_score = 2.0 / 61.0

    mock_result = MagicMock()
    mock_result.all.return_value = [mock_row]

    mock_conn = MagicMock()
    mock_conn.dialect.name = "postgresql"

    def capture_execute(stmt: Any, params: Any = None) -> MagicMock:
        executed.append((str(stmt), params))
        return mock_result

    mock_conn.execute.side_effect = capture_execute

    mock_cm = MagicMock()
    mock_cm.__enter__.return_value = mock_conn
    mock_cm.__exit__.return_value = False

    mock_engine = MagicMock()
    mock_engine.begin.return_value = mock_cm

    adapter = PostgresHybridRetrieverAdapter(mock_engine, embedding_dim=3)

    async def run() -> None:
        results = await adapter.search_hybrid(
            HybridSearchQuery(
                persona_id="p1",
                query_text="Привет! cello & (Прагу) :* 'quote'",
                limit=3,
                rrf_k=60,
                allowed_visibilities=("public", "family"),
            ),
            query_embedding=(0.2, 0.4, 0.6),
        )
        assert len(results) == 1
        assert results[0].fact_id == "f1"
        assert results[0].persona_id == "p1"
        assert results[0].visibility == "family"
        assert results[0].score == pytest.approx(1.0)

    asyncio.run(run())

    ddl_statements = "\n".join(stmt for stmt, _ in executed[:-2])
    assert "to_tsvector('russian', content)" in ddl_statements
    assert "visibility TEXT NOT NULL DEFAULT 'public'" in ddl_statements
    assert "ADD COLUMN IF NOT EXISTS visibility TEXT NOT NULL DEFAULT 'public'" in ddl_statements
    assert (
        "CREATE INDEX IF NOT EXISTS ix_persona_fact_chunks_persona_visibility "
        "ON persona_fact_chunks (persona_id, visibility)"
    ) in ddl_statements

    iterative_scan_stmt, iterative_scan_params = executed[-2]
    assert iterative_scan_stmt == "SET LOCAL hnsw.iterative_scan = 'relaxed_order'"
    assert iterative_scan_params is None

    hybrid_sql, hybrid_params = executed[-1]
    normalized_sql = " ".join(hybrid_sql.split())
    assert (
        normalized_sql.count(
            "WHERE persona_id = :persona_id AND visibility = ANY(:allowed_visibilities)"
        )
        == 2
    )
    assert "ROW_NUMBER() OVER (ORDER BY distance ASC, fact_id ASC)" in normalized_sql
    assert "to_tsquery('russian', :fts_query)" in hybrid_sql
    assert ":fts_query <> ''" in hybrid_sql
    assert "FULL OUTER JOIN fts_hits" in hybrid_sql
    assert hybrid_params["persona_id"] == "p1"
    assert hybrid_params["allowed_visibilities"] == ["public", "family"]
    assert hybrid_params["query_vec"] == "[0.2,0.4,0.6]"
    assert hybrid_params["fts_query"] == "привет | cello | прагу | quote"
    assert hybrid_params["rrf_k"] == 60
    assert hybrid_params["limit"] == 3


def test_postgres_retriever_persists_and_scopes_visibility_in_crud_queries() -> None:
    executed: list[tuple[str, Any]] = []

    mock_row = MagicMock()
    mock_row.fact_id = "f-fam"
    mock_row.content_hash = "hash-1"

    mock_result = MagicMock()
    mock_result.all.return_value = [mock_row]
    mock_result.rowcount = 1

    mock_conn = MagicMock()
    mock_conn.dialect.name = "postgresql"

    def capture_execute(stmt: Any, params: Any = None) -> MagicMock:
        executed.append((str(stmt), params))
        return mock_result

    mock_conn.execute.side_effect = capture_execute

    mock_cm = MagicMock()
    mock_cm.__enter__.return_value = mock_conn
    mock_cm.__exit__.return_value = False

    mock_engine = MagicMock()
    mock_engine.begin.return_value = mock_cm

    adapter = PostgresHybridRetrieverAdapter(mock_engine, embedding_dim=3)

    async def run() -> None:
        await adapter.index_facts(
            [
                IndexedFactDocument(
                    fact_id="f-fam",
                    persona_id="p1",
                    content="Family dinner",
                    embedding=(0.1, 0.2, 0.3),
                    content_hash="hash-1",
                    visibility="family",
                )
            ]
        )
        hashes_all = await adapter.get_indexed_hashes("p1")
        hashes_fam = await adapter.get_indexed_hashes("p1", visibility="family")
        deleted_all = await adapter.delete_stale_facts("p1", ["f-fam"])
        deleted_fam = await adapter.delete_stale_facts("p1", ["f-fam"], visibility="family")
        deleted_empty_fam = await adapter.delete_stale_facts("p1", [], visibility="family")
        assert hashes_all == {"f-fam": "hash-1"}
        assert hashes_fam == {"f-fam": "hash-1"}
        assert deleted_all == 1
        assert deleted_fam == 1
        assert deleted_empty_fam == 1

    asyncio.run(run())

    # After initialize_sync DDL, the last 6 statements are:
    # upsert, hashes_all, hashes_fam, deleted_all, deleted_fam, deleted_empty_fam
    upsert_sql, upsert_params = executed[-6]
    assert "visibility" in upsert_sql
    assert "visibility = EXCLUDED.visibility" in upsert_sql
    assert upsert_params == [
        {
            "persona_id": "p1",
            "fact_id": "f-fam",
            "content": "Family dinner",
            "embedding": "[0.1,0.2,0.3]",
            "content_hash": "hash-1",
            "visibility": "family",
        }
    ]

    hashes_all_sql, hashes_all_params = executed[-5]
    assert "visibility = :visibility" not in hashes_all_sql
    assert hashes_all_params == {"persona_id": "p1"}

    hashes_fam_sql, hashes_fam_params = executed[-4]
    assert "visibility = :visibility" in hashes_fam_sql
    assert hashes_fam_params == {"persona_id": "p1", "visibility": "family"}

    del_all_sql, del_all_params = executed[-3]
    assert "visibility = :visibility" not in del_all_sql
    assert del_all_params == {"persona_id": "p1", "active_ids": ["f-fam"]}

    del_fam_sql, del_fam_params = executed[-2]
    assert "visibility = :visibility" in del_fam_sql
    assert del_fam_params == {"persona_id": "p1", "active_ids": ["f-fam"], "visibility": "family"}

    del_empty_fam_sql, del_empty_fam_params = executed[-1]
    assert "visibility = :visibility" in del_empty_fam_sql
    assert del_empty_fam_params == {"persona_id": "p1", "visibility": "family"}


@pytest.mark.skipif(
    not os.getenv("REBURN_TEST_POSTGRES_URL"),
    reason="requires a local PostgreSQL + pgvector database",
)
def test_postgres_retriever_roundtrip_live_pgvector() -> None:
    engine = create_engine(os.environ["REBURN_TEST_POSTGRES_URL"])
    adapter = PostgresHybridRetrieverAdapter(engine, embedding_dim=3)

    async def run() -> None:
        await adapter.index_facts(
            [
                IndexedFactDocument(
                    fact_id="live-1",
                    persona_id="live-p1",
                    content="Гуляли в Праге весной",
                    embedding=(1.0, 0.0, 0.0),
                    content_hash="h-pub",
                    visibility="public",
                ),
                IndexedFactDocument(
                    fact_id="live-1-fam",
                    persona_id="live-p1",
                    content="Семейный ужин в Праге",
                    embedding=(1.0, 0.0, 0.0),
                    content_hash="h-fam",
                    visibility="family",
                ),
                IndexedFactDocument(
                    fact_id="live-2",
                    persona_id="live-p2",
                    content="Гуляли в Праге весной",
                    embedding=(1.0, 0.0, 0.0),
                    content_hash="h-other",
                    visibility="public",
                ),
            ]
        )
        default_results = await adapter.search_hybrid(
            HybridSearchQuery(persona_id="live-p1", query_text="Привет! Расскажи про Прагу & (весну)?", limit=5),
            query_embedding=(1.0, 0.0, 0.0),
        )
        assert [r.fact_id for r in default_results] == ["live-1"]
        assert default_results[0].visibility == "public"

        family_results = await adapter.search_hybrid(
            HybridSearchQuery(
                persona_id="live-p1",
                query_text="Прага",
                limit=5,
                allowed_visibilities=("public", "family"),
            ),
            query_embedding=(1.0, 0.0, 0.0),
        )
        assert {r.fact_id for r in family_results} == {"live-1", "live-1-fam"}
        assert await adapter.get_indexed_hashes("live-p1", visibility="family") == {"live-1-fam": "h-fam"}

    asyncio.run(run())


def test_chunk_redacted_messages_splits_on_qa_turns_and_time_gaps() -> None:
    t0 = datetime(2025, 5, 1, 18, 0, tzinfo=UTC)
    chunks = chunk_redacted_messages(
        [
            RedactedChunk(chunk_id="m1", persona_id="p1", speaker="Alex", text="Where did you go?", timestamp=t0),
            RedactedChunk(
                chunk_id="m2",
                persona_id="p1",
                speaker="Maria",
                text="To Prague.",
                timestamp=t0 + timedelta(minutes=1),
            ),
            RedactedChunk(
                chunk_id="m3",
                persona_id="p1",
                speaker="Maria",
                text="Visited the jazz club.",
                timestamp=t0 + timedelta(minutes=2),
            ),
            # New question after an answer -> starts a new Q&A chunk in the same session
            RedactedChunk(
                chunk_id="m4",
                persona_id="p1",
                speaker="Alex",
                text="Did you like it?",
                timestamp=t0 + timedelta(minutes=3),
            ),
            RedactedChunk(
                chunk_id="m5",
                persona_id="p1",
                speaker="Maria",
                text="Yes, loved it.",
                timestamp=t0 + timedelta(minutes=4),
            ),
            # Time gap > 30 min -> starts a new session chunk even without a question
            RedactedChunk(
                chunk_id="m6",
                persona_id="p1",
                speaker="Maria",
                text="Home now.",
                timestamp=t0 + timedelta(minutes=60),
            ),
        ],
        session_gap_seconds=1800,
    )

    assert len(chunks) == 3
    assert chunks[0].message_ids == ("m1", "m2", "m3")
    assert chunks[0].content.startswith("[Session: 2025-05-01 18:00 | Speakers: Alex, Maria]")
    assert chunks[1].message_ids == ("m4", "m5")
    assert chunks[2].message_ids == ("m6",)

    # Consecutive opening questions stay in one chunk until answered; missing timestamps never crash gap checks
    consecutive_q_chunks = chunk_redacted_messages(
        [
            RedactedChunk(chunk_id="q1", persona_id="p1", speaker="Alex", text="Are you home?", timestamp=t0),
            RedactedChunk(chunk_id="q2", persona_id="p1", speaker="Alex", text="Did you eat?", timestamp=None),
            RedactedChunk(chunk_id="a1", persona_id="p1", speaker="Maria", text="Just got back.", timestamp=t0),
        ]
    )
    assert len(consecutive_q_chunks) == 1
    assert consecutive_q_chunks[0].message_ids == ("q1", "q2", "a1")

    with pytest.raises(ValueError, match="session_gap_seconds"):
        chunk_redacted_messages(
            [RedactedChunk(chunk_id="m1", persona_id="p1", speaker="Alex", text="Hi")],
            session_gap_seconds=0,
        )
    for bad_max_chars in (0, 4001):
        with pytest.raises(ValueError, match="max_chunk_chars"):
            chunk_redacted_messages(
                [RedactedChunk(chunk_id="m1", persona_id="p1", speaker="Alex", text="Hi")],
                max_chunk_chars=bad_max_chars,
            )


def test_persona_archive_indexer_is_idempotent_and_prunes_stale_chunks() -> None:
    class CountingEmbedder(FakeEmbeddingAdapter):
        def __init__(self) -> None:
            self.calls: list[list[str]] = []

        async def embed_texts(self, texts: list[str]) -> list[list[float]]:
            self.calls.append(list(texts))
            return await super().embed_texts(texts)

    embedder = CountingEmbedder()
    retriever = FakeRetrieverAdapter()
    indexer = PersonaArchiveIndexer(embedder=embedder, retriever=retriever)
    t0 = datetime(2025, 5, 1, 18, 0, tzinfo=UTC)

    archive_v1 = ArchiveIngestInput(
        persona_id="p1",
        messages=[
            RawChatMessage(message_id="m1", speaker="Alex", text="Coffee?", timestamp=t0),
            RawChatMessage(
                message_id="m2",
                speaker="Maria",
                text="Yes, reach me at user@example.com",
                timestamp=t0 + timedelta(minutes=1),
            ),
            RawChatMessage(
                message_id="m3",
                speaker="Alex",
                text="Tea later?",
                timestamp=t0 + timedelta(minutes=45),
            ),
        ],
    )

    async def run() -> None:
        first = await indexer.index_archive(archive_v1)
        assert first.total_chunks == 2
        assert first.indexed_chunks == 2
        assert first.skipped_unchanged == 0
        assert first.deleted_stale == 0
        assert len(embedder.calls) == 1

        # Second run with identical data: 0 embed calls, 2 skipped
        second = await indexer.index_archive(archive_v1)
        assert second.total_chunks == 2
        assert second.indexed_chunks == 0
        assert second.skipped_unchanged == 2
        assert second.deleted_stale == 0
        assert len(embedder.calls) == 1

        # Updated archive: m3 removed, m2 text changed -> 1 re-indexed, 1 stale deleted
        archive_v2 = ArchiveIngestInput(
            persona_id="p1",
            messages=[
                RawChatMessage(message_id="m1", speaker="Alex", text="Coffee?", timestamp=t0),
                RawChatMessage(
                    message_id="m2",
                    speaker="Maria",
                    text="Yes, espresso please",
                    timestamp=t0 + timedelta(minutes=1),
                ),
            ],
        )
        third = await indexer.index_archive(archive_v2)
        assert third.total_chunks == 1
        assert third.indexed_chunks == 1
        assert third.skipped_unchanged == 0
        assert third.deleted_stale == 1
        assert len(embedder.calls) == 2

    asyncio.run(run())


def test_persona_archive_indexer_scopes_hashes_documents_and_pruning_by_visibility() -> None:
    from collections.abc import Sequence

    class CircleScopedSpyRetriever:
        def __init__(self) -> None:
            self.docs: dict[tuple[str, str], IndexedFactDocument] = {}
            self.hash_calls: list[tuple[str, VisibilityCircle | None]] = []
            self.delete_calls: list[tuple[str, tuple[str, ...], VisibilityCircle | None]] = []

        async def get_indexed_hashes(
            self,
            persona_id: str,
            visibility: VisibilityCircle | None = None,
        ) -> dict[str, str]:
            self.hash_calls.append((persona_id, visibility))
            return {
                doc.fact_id: doc.content_hash
                for doc in self.docs.values()
                if doc.persona_id == persona_id
                and (visibility is None or doc.visibility == visibility)
            }

        async def index_facts(self, facts: list[IndexedFactDocument]) -> None:
            for fact in facts:
                self.docs[(fact.persona_id, fact.fact_id)] = fact

        async def delete_stale_facts(
            self,
            persona_id: str,
            active_fact_ids: Sequence[str],
            visibility: VisibilityCircle | None = None,
        ) -> int:
            self.delete_calls.append((persona_id, tuple(active_fact_ids), visibility))
            active = set(active_fact_ids)
            stale = [
                key
                for key, doc in self.docs.items()
                if doc.persona_id == persona_id
                and (visibility is None or doc.visibility == visibility)
                and doc.fact_id not in active
            ]
            for key in stale:
                del self.docs[key]
            return len(stale)

        async def search_hybrid(
            self,
            query: HybridSearchQuery,
            query_embedding: Sequence[float],
        ) -> list[RetrievedFact]:
            _ = (query, query_embedding)
            return []

    spy = CircleScopedSpyRetriever()
    retriever_port: RetrieverPort = spy
    indexer = PersonaArchiveIndexer(embedder=FakeEmbeddingAdapter(), retriever=retriever_port)
    t0 = datetime(2025, 5, 1, 18, 0, tzinfo=UTC)

    public_archive = ArchiveIngestInput(
        persona_id="p1",
        visibility="public",
        messages=[RawChatMessage(message_id="1", speaker="Alex", text="Public bio", timestamp=t0)],
    )
    family_archive = ArchiveIngestInput(
        persona_id="p1",
        visibility="family",
        messages=[RawChatMessage(message_id="1", speaker="Alex", text="Family secret", timestamp=t0)],
    )

    async def run() -> None:
        r_pub = await indexer.index_archive(public_archive)
        assert r_pub.indexed_chunks == 1
        assert r_pub.deleted_stale == 0

        r_fam = await indexer.index_archive(family_archive)
        assert r_fam.indexed_chunks == 1
        assert r_fam.deleted_stale == 0

        assert spy.hash_calls == [("p1", "public"), ("p1", "family")]
        assert [c[2] for c in spy.delete_calls] == ["public", "family"]
        stored_visibilities = {doc.visibility for doc in spy.docs.values()}
        assert stored_visibilities == {"public", "family"}
        assert len(spy.docs) == 2

        # Re-indexing family archive skips unchanged without touching public
        r_fam_again = await indexer.index_archive(family_archive)
        assert r_fam_again.skipped_unchanged == 1
        assert r_fam_again.indexed_chunks == 0
        assert r_fam_again.deleted_stale == 0
        assert len(spy.docs) == 2

        # Default backward-compatible call without visibility returns all hashes for persona
        all_hashes = await retriever_port.get_indexed_hashes("p1")
        assert len(all_hashes) == 2

    asyncio.run(run())


