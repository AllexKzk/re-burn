import asyncio
import math
import threading
import unicodedata
from collections.abc import Sequence

from sqlalchemy import Engine, text
from sqlalchemy.engine import Connection

from app.personas.domain import (
    HybridSearchQuery,
    IndexedFactDocument,
    RetrievedFact,
    VisibilityCircle,
    neutralize_untrusted_text,
    scrub_pii,
)

_SCHEMA_LOCK_ID = 726385242
DEFAULT_EMBEDDING_DIM = 1536
MAX_FTS_QUERY_TOKENS = 64


def build_fts_or_query(query_text: str, *, max_tokens: int = MAX_FTS_QUERY_TOKENS) -> str:
    """Sanitize user input into an OR-joined `tsquery` string (`tok1 | tok2`).

    Keeps only Unicode letters and ASCII decimal digits, stripping all `tsquery`
    operators and punctuation so untrusted input cannot trigger a `tsquery` syntax error.
    Returns `""` when no searchable tokens remain.
    """
    if max_tokens < 1:
        raise ValueError("max_tokens must be at least 1")
    tokens: list[str] = []
    seen: set[str] = set()
    buf: list[str] = []

    for ch in query_text.lower():
        if unicodedata.category(ch).startswith("L") or ("0" <= ch <= "9"):
            buf.append(ch)
        elif buf:
            tok = "".join(buf)
            buf.clear()
            if tok not in seen:
                seen.add(tok)
                tokens.append(tok)
                if len(tokens) >= max_tokens:
                    return " | ".join(tokens)

    if buf and len(tokens) < max_tokens:
        tok = "".join(buf)
        if tok not in seen:
            tokens.append(tok)

    return " | ".join(tokens)


def _format_vector_literal(embedding: Sequence[float], expected_dim: int) -> str:
    """Validate embedding dimension/finiteness and format as a pgvector literal."""
    if len(embedding) != expected_dim:
        raise ValueError(f"Expected embedding dimension {expected_dim}, got {len(embedding)}")
    values: list[str] = []
    for item in embedding:
        val = float(item)
        if not math.isfinite(val):
            raise ValueError("Embedding must contain only finite floats")
        values.append(repr(val))
    return f"[{','.join(values)}]"


class PostgresHybridRetrieverAdapter:
    """PostgreSQL + pgvector + tsvector Hybrid RAG adapter using Reciprocal Rank Fusion."""

    def __init__(self, engine: Engine, *, embedding_dim: int = DEFAULT_EMBEDDING_DIM) -> None:
        if embedding_dim < 1:
            raise ValueError("embedding_dim must be at least 1")
        self._engine = engine
        self._embedding_dim = embedding_dim
        self._init_lock = threading.Lock()
        self._initialized = False

    def _ensure_initialized(self, connection: Connection) -> None:
        if self._initialized:
            return
        with self._init_lock:
            if not self._initialized:
                self.initialize_sync(connection)
                self._initialized = True

    def initialize_sync(self, connection: Connection) -> None:
        """Create pgvector extension, table, and hybrid search indexes idempotently."""
        if connection.dialect.name != "postgresql":
            raise RuntimeError("PostgresHybridRetrieverAdapter requires a PostgreSQL engine")
        connection.execute(text("SELECT pg_advisory_xact_lock(:lock_id)"), {"lock_id": _SCHEMA_LOCK_ID})
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        dim = self._embedding_dim
        connection.execute(
            text(
                "CREATE TABLE IF NOT EXISTS persona_fact_chunks ("
                "persona_id TEXT NOT NULL, "
                "fact_id TEXT NOT NULL, "
                "content TEXT NOT NULL, "
                f"embedding vector({dim}) NOT NULL, "
                "content_hash TEXT NOT NULL DEFAULT '', "
                "visibility TEXT NOT NULL DEFAULT 'public', "
                "content_tsv tsvector GENERATED ALWAYS AS (to_tsvector('russian', content)) STORED, "
                "PRIMARY KEY (persona_id, fact_id)"
                ")"
            )
        )
        connection.execute(
            text(
                "ALTER TABLE persona_fact_chunks "
                "ADD COLUMN IF NOT EXISTS content_hash TEXT NOT NULL DEFAULT ''"
            )
        )
        connection.execute(
            text(
                "ALTER TABLE persona_fact_chunks "
                "ADD COLUMN IF NOT EXISTS visibility TEXT NOT NULL DEFAULT 'public'"
            )
        )
        connection.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_persona_fact_chunks_persona_id "
                "ON persona_fact_chunks (persona_id)"
            )
        )
        connection.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_persona_fact_chunks_persona_visibility "
                "ON persona_fact_chunks (persona_id, visibility)"
            )
        )
        connection.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_persona_fact_chunks_tsv "
                "ON persona_fact_chunks USING GIN (content_tsv)"
            )
        )
        connection.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_persona_fact_chunks_embedding_hnsw "
                "ON persona_fact_chunks USING hnsw (embedding vector_cosine_ops)"
            )
        )

    def _get_indexed_hashes_sync(
        self,
        persona_id: str,
        visibility: VisibilityCircle | None = None,
    ) -> dict[str, str]:
        sql = "SELECT fact_id, content_hash FROM persona_fact_chunks WHERE persona_id = :persona_id"
        params: dict[str, object] = {"persona_id": persona_id}
        if visibility is not None:
            sql += " AND visibility = :visibility"
            params["visibility"] = visibility
        with self._engine.begin() as connection:
            self._ensure_initialized(connection)
            rows = connection.execute(text(sql), params).all()
        return {str(row.fact_id): str(row.content_hash) for row in rows}

    def _index_facts_sync(self, facts: list[IndexedFactDocument]) -> None:
        if not facts:
            return
        rows = [
            {
                "persona_id": fact.persona_id,
                "fact_id": fact.fact_id,
                "content": neutralize_untrusted_text(scrub_pii(fact.content)),
                "embedding": _format_vector_literal(fact.embedding, self._embedding_dim),
                "content_hash": fact.content_hash,
                "visibility": fact.visibility,
            }
            for fact in facts
        ]
        upsert_sql = text(
            "INSERT INTO persona_fact_chunks "
            "(persona_id, fact_id, content, embedding, content_hash, visibility) "
            "VALUES (:persona_id, :fact_id, :content, CAST(:embedding AS vector), :content_hash, :visibility) "
            "ON CONFLICT (persona_id, fact_id) DO UPDATE SET "
            "content = EXCLUDED.content, "
            "embedding = EXCLUDED.embedding, "
            "content_hash = EXCLUDED.content_hash, "
            "visibility = EXCLUDED.visibility"
        )
        with self._engine.begin() as connection:
            self._ensure_initialized(connection)
            connection.execute(upsert_sql, rows)

    def _delete_stale_facts_sync(
        self,
        persona_id: str,
        active_fact_ids: Sequence[str],
        visibility: VisibilityCircle | None = None,
    ) -> int:
        sql = "DELETE FROM persona_fact_chunks WHERE persona_id = :persona_id"
        params: dict[str, object] = {"persona_id": persona_id}
        if visibility is not None:
            sql += " AND visibility = :visibility"
            params["visibility"] = visibility
        if active_fact_ids:
            sql += " AND NOT (fact_id = ANY(:active_ids))"
            params["active_ids"] = list(active_fact_ids)
        with self._engine.begin() as connection:
            self._ensure_initialized(connection)
            result = connection.execute(text(sql), params)
        return int(result.rowcount or 0)

    def _search_hybrid_sync(
        self,
        query: HybridSearchQuery,
        query_embedding: Sequence[float],
    ) -> list[RetrievedFact]:
        query_vec = _format_vector_literal(query_embedding, self._embedding_dim)
        fts_query = build_fts_or_query(query.query_text)
        candidate_limit = max(query.limit * 4, 20)
        hybrid_sql = text(
            "WITH vector_hits AS ("
            "  SELECT fact_id, content, visibility, "
            "         ROW_NUMBER() OVER (ORDER BY distance ASC, fact_id ASC) AS v_rank "
            "  FROM ("
            "    SELECT fact_id, content, visibility, "
            "           (embedding <=> CAST(:query_vec AS vector)) AS distance "
            "    FROM persona_fact_chunks "
            "    WHERE persona_id = :persona_id "
            "      AND visibility = ANY(:allowed_visibilities) "
            "    ORDER BY embedding <=> CAST(:query_vec AS vector) ASC "
            "    LIMIT :candidate_limit"
            "  ) AS vc"
            "), "
            "fts_hits AS ("
            "  SELECT fact_id, content, visibility, "
            "         ROW_NUMBER() OVER ("
            "             ORDER BY ts_rank_cd(content_tsv, to_tsquery('russian', :fts_query)) DESC, fact_id ASC"
            "         ) AS f_rank "
            "  FROM persona_fact_chunks "
            "  WHERE persona_id = :persona_id "
            "    AND visibility = ANY(:allowed_visibilities) "
            "    AND :fts_query <> '' "
            "    AND content_tsv @@ to_tsquery('russian', :fts_query) "
            "  ORDER BY ts_rank_cd(content_tsv, to_tsquery('russian', :fts_query)) DESC, fact_id ASC "
            "  LIMIT :candidate_limit"
            ") "
            "SELECT "
            "  COALESCE(v.fact_id, f.fact_id) AS fact_id, "
            "  COALESCE(v.content, f.content) AS content, "
            "  COALESCE(v.visibility, f.visibility) AS visibility, "
            "  (COALESCE(1.0 / (:rrf_k + v.v_rank), 0.0) + COALESCE(1.0 / (:rrf_k + f.f_rank), 0.0)) AS rrf_score "
            "FROM vector_hits v "
            "FULL OUTER JOIN fts_hits f ON v.fact_id = f.fact_id "
            "ORDER BY rrf_score DESC, fact_id ASC "
            "LIMIT :limit"
        )
        with self._engine.begin() as connection:
            self._ensure_initialized(connection)
            connection.execute(text("SET LOCAL hnsw.iterative_scan = 'relaxed_order'"))
            rows = connection.execute(
                hybrid_sql,
                {
                    "persona_id": query.persona_id,
                    "allowed_visibilities": list(query.allowed_visibilities),
                    "query_vec": query_vec,
                    "fts_query": fts_query,
                    "candidate_limit": candidate_limit,
                    "rrf_k": query.rrf_k,
                    "limit": query.limit,
                },
            ).all()

        max_possible = 2.0 / (query.rrf_k + 1)
        return [
            RetrievedFact(
                fact_id=row.fact_id,
                persona_id=query.persona_id,
                content=row.content,
                score=min(1.0, max(0.0, float(row.rrf_score) / max_possible)),
                visibility=row.visibility,
            )
            for row in rows
        ]

    async def get_indexed_hashes(
        self,
        persona_id: str,
        visibility: VisibilityCircle | None = None,
    ) -> dict[str, str]:
        """Return `{fact_id: content_hash}` currently stored for `persona_id`."""
        return await asyncio.to_thread(self._get_indexed_hashes_sync, persona_id, visibility)

    async def index_facts(self, facts: list[IndexedFactDocument]) -> None:
        """Index PII-scrubbed fact documents and embeddings into PostgreSQL."""
        await asyncio.to_thread(self._index_facts_sync, facts)

    async def delete_stale_facts(
        self,
        persona_id: str,
        active_fact_ids: Sequence[str],
        visibility: VisibilityCircle | None = None,
    ) -> int:
        """Remove obsolete facts for `persona_id` from both vector and FTS indexes."""
        return await asyncio.to_thread(
            self._delete_stale_facts_sync,
            persona_id,
            active_fact_ids,
            visibility,
        )

    async def search_hybrid(
        self,
        query: HybridSearchQuery,
        query_embedding: Sequence[float],
    ) -> list[RetrievedFact]:
        """Run persona-scoped vector + full-text Hybrid RAG search with RRF."""
        return await asyncio.to_thread(self._search_hybrid_sync, query, query_embedding)
