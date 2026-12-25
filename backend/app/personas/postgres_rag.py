import asyncio
import json
import math
import threading
import unicodedata
from collections.abc import Sequence
from typing import Any

from sqlalchemy import Engine, text
from sqlalchemy.engine import Connection

from app.personas.application import EmbeddingPort, PersonaProfile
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
        connection.execute(
            text(
                "CREATE TABLE IF NOT EXISTS persona_profiles ("
                "persona_id TEXT PRIMARY KEY, "
                "owner_user_id INTEGER NULL, "
                "tone TEXT NOT NULL, "
                "vocabulary_notes_json TEXT NOT NULL, "
                "boundaries_json TEXT NOT NULL, "
                "updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()"
                ")"
            )
        )
        connection.execute(
            text(
                "CREATE TABLE IF NOT EXISTS persona_chat_messages ("
                "id BIGSERIAL PRIMARY KEY, "
                "persona_id TEXT NOT NULL, "
                "user_id INTEGER NULL, "
                "role TEXT NOT NULL, "
                "content TEXT NOT NULL, "
                "cited_fact_ids_json TEXT NOT NULL DEFAULT '[]', "
                "tool_calls_json TEXT NOT NULL DEFAULT '[]', "
                "insufficient_evidence BOOLEAN NOT NULL DEFAULT FALSE, "
                "created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()"
                ")"
            )
        )
        connection.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_persona_chat_messages_persona_id "
                "ON persona_chat_messages (persona_id, id)"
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

    def _save_profile_sync(
        self,
        persona_id: str,
        profile: PersonaProfile,
        owner_user_id: int | None = None,
    ) -> None:
        upsert_sql = text(
            "INSERT INTO persona_profiles "
            "(persona_id, owner_user_id, tone, vocabulary_notes_json, boundaries_json) "
            "VALUES (:persona_id, :owner_user_id, :tone, :vocabulary_notes_json, :boundaries_json) "
            "ON CONFLICT (persona_id) DO UPDATE SET "
            "owner_user_id = COALESCE(EXCLUDED.owner_user_id, persona_profiles.owner_user_id), "
            "tone = EXCLUDED.tone, "
            "vocabulary_notes_json = EXCLUDED.vocabulary_notes_json, "
            "boundaries_json = EXCLUDED.boundaries_json, "
            "updated_at = NOW()"
        )
        with self._engine.begin() as connection:
            self._ensure_initialized(connection)
            connection.execute(
                upsert_sql,
                {
                    "persona_id": persona_id,
                    "owner_user_id": owner_user_id,
                    "tone": profile.tone,
                    "vocabulary_notes_json": json.dumps(profile.vocabulary_notes, ensure_ascii=False),
                    "boundaries_json": json.dumps(profile.boundaries, ensure_ascii=False),
                },
            )

    async def save_profile(
        self,
        persona_id: str,
        profile: PersonaProfile,
        *,
        owner_user_id: int | None = None,
    ) -> None:
        """Persist extracted PersonaProfile for a persona."""
        await asyncio.to_thread(self._save_profile_sync, persona_id, profile, owner_user_id)

    def _get_persona_status_sync(
        self,
        persona_id: str,
    ) -> tuple[PersonaProfile | None, int, list[str]]:
        with self._engine.begin() as connection:
            self._ensure_initialized(connection)
            profile_row = connection.execute(
                text(
                    "SELECT tone, vocabulary_notes_json, boundaries_json "
                    "FROM persona_profiles WHERE persona_id = :persona_id"
                ),
                {"persona_id": persona_id},
            ).one_or_none()
            chunk_count = int(
                connection.execute(
                    text("SELECT COUNT(*) FROM persona_fact_chunks WHERE persona_id = :persona_id"),
                    {"persona_id": persona_id},
                ).scalar_one()
            )
            vis_rows = connection.execute(
                text(
                    "SELECT DISTINCT visibility FROM persona_fact_chunks "
                    "WHERE persona_id = :persona_id ORDER BY visibility ASC"
                ),
                {"persona_id": persona_id},
            ).all()

        profile: PersonaProfile | None = None
        if profile_row is not None:
            profile = PersonaProfile(
                tone=str(profile_row.tone),
                vocabulary_notes=list(json.loads(str(profile_row.vocabulary_notes_json))),
                boundaries=list(json.loads(str(profile_row.boundaries_json))),
            )
        visibilities = [str(row.visibility) for row in vis_rows]
        return profile, chunk_count, visibilities

    async def get_persona_status(
        self,
        persona_id: str,
    ) -> tuple[PersonaProfile | None, int, list[str]]:
        """Return (profile, chunk_count, visibilities) for a persona."""
        return await asyncio.to_thread(self._get_persona_status_sync, persona_id)

    def _clear_persona_sync(self, persona_id: str) -> int:
        with self._engine.begin() as connection:
            self._ensure_initialized(connection)
            res = connection.execute(
                text("DELETE FROM persona_fact_chunks WHERE persona_id = :persona_id"),
                {"persona_id": persona_id},
            )
            connection.execute(
                text("DELETE FROM persona_profiles WHERE persona_id = :persona_id"),
                {"persona_id": persona_id},
            )
        return int(res.rowcount or 0)

    async def clear_persona(self, persona_id: str) -> int:
        """Delete all indexed chunks and profile for `persona_id`."""
        return await asyncio.to_thread(self._clear_persona_sync, persona_id)

    def _append_chat_message_sync(
        self,
        persona_id: str,
        role: str,
        content: str,
        *,
        user_id: int | None = None,
        cited_fact_ids: Sequence[str] = (),
        tool_calls_made: Sequence[str] = (),
        insufficient_evidence: bool = False,
    ) -> None:
        with self._engine.begin() as connection:
            self._ensure_initialized(connection)
            connection.execute(
                text(
                    "INSERT INTO persona_chat_messages "
                    "(persona_id, user_id, role, content, cited_fact_ids_json, tool_calls_json, insufficient_evidence) "
                    "VALUES (:persona_id, :user_id, :role, :content, :cited_fact_ids_json, :tool_calls_json, :insufficient_evidence)"
                ),
                {
                    "persona_id": persona_id,
                    "user_id": user_id,
                    "role": role,
                    "content": content,
                    "cited_fact_ids_json": json.dumps(list(cited_fact_ids), ensure_ascii=False),
                    "tool_calls_json": json.dumps(list(tool_calls_made), ensure_ascii=False),
                    "insufficient_evidence": insufficient_evidence,
                },
            )

    async def append_chat_message(
        self,
        persona_id: str,
        role: str,
        content: str,
        *,
        user_id: int | None = None,
        cited_fact_ids: Sequence[str] = (),
        tool_calls_made: Sequence[str] = (),
        insufficient_evidence: bool = False,
    ) -> None:
        """Persist a single chat turn for `persona_id`."""
        await asyncio.to_thread(
            self._append_chat_message_sync,
            persona_id,
            role,
            content,
            user_id=user_id,
            cited_fact_ids=cited_fact_ids,
            tool_calls_made=tool_calls_made,
            insufficient_evidence=insufficient_evidence,
        )

    def _list_chat_messages_sync(self, persona_id: str, limit: int = 100) -> list[dict[str, Any]]:
        with self._engine.begin() as connection:
            self._ensure_initialized(connection)
            rows = connection.execute(
                text(
                    "SELECT id, role, content, cited_fact_ids_json, tool_calls_json, "
                    "insufficient_evidence, created_at "
                    "FROM persona_chat_messages "
                    "WHERE persona_id = :persona_id "
                    "ORDER BY id DESC LIMIT :limit"
                ),
                {"persona_id": persona_id, "limit": limit},
            ).all()
        items = [
            {
                "id": int(row.id),
                "role": str(row.role),
                "content": str(row.content),
                "cited_fact_ids": list(json.loads(str(row.cited_fact_ids_json))),
                "tool_calls_made": list(json.loads(str(row.tool_calls_json))),
                "insufficient_evidence": bool(row.insufficient_evidence),
                "created_at": row.created_at.isoformat() if hasattr(row.created_at, "isoformat") else str(row.created_at),
            }
            for row in rows
        ]
        items.reverse()
        return items

    async def list_chat_messages(self, persona_id: str, *, limit: int = 100) -> list[dict[str, Any]]:
        """Return persisted chat messages for `persona_id` in chronological order."""
        return await asyncio.to_thread(self._list_chat_messages_sync, persona_id, limit)

    def _clear_chat_messages_sync(self, persona_id: str) -> int:
        with self._engine.begin() as connection:
            self._ensure_initialized(connection)
            res = connection.execute(
                text("DELETE FROM persona_chat_messages WHERE persona_id = :persona_id"),
                {"persona_id": persona_id},
            )
        return int(res.rowcount or 0)

    async def clear_chat_messages(self, persona_id: str) -> int:
        """Delete persisted chat history for `persona_id`."""
        return await asyncio.to_thread(self._clear_chat_messages_sync, persona_id)

    def _get_fact_contents_sync(self, persona_id: str, fact_ids: Sequence[str]) -> list[str]:
        if not fact_ids:
            return []
        with self._engine.begin() as connection:
            self._ensure_initialized(connection)
            rows = connection.execute(
                text(
                    "SELECT fact_id, content FROM persona_fact_chunks "
                    "WHERE persona_id = :persona_id AND fact_id = ANY(:fact_ids)"
                ),
                {"persona_id": persona_id, "fact_ids": list(fact_ids)},
            ).all()
        by_id = {str(row.fact_id): str(row.content) for row in rows}
        return [by_id[fid] for fid in fact_ids if fid in by_id]

    async def get_fact_contents(self, persona_id: str, fact_ids: Sequence[str]) -> list[str]:
        """Fetch stored chunk texts for the given `fact_ids`."""
        return await asyncio.to_thread(self._get_fact_contents_sync, persona_id, fact_ids)

    def _get_fact_chunk_sync(self, persona_id: str, fact_id: str) -> dict[str, str] | None:
        with self._engine.begin() as connection:
            self._ensure_initialized(connection)
            row = connection.execute(
                text(
                    "SELECT fact_id, content, visibility FROM persona_fact_chunks "
                    "WHERE persona_id = :persona_id AND fact_id = :fact_id"
                ),
                {"persona_id": persona_id, "fact_id": fact_id},
            ).one_or_none()
        if row is None:
            return None
        return {
            "fact_id": str(row.fact_id),
            "content": str(row.content),
            "visibility": str(row.visibility),
        }

    async def get_fact_chunk(self, persona_id: str, fact_id: str) -> dict[str, str] | None:
        """Fetch a single stored chunk (`fact_id`, `content`, `visibility`) for `persona_id`."""
        return await asyncio.to_thread(self._get_fact_chunk_sync, persona_id, fact_id)


class PostgresPersonaMemoryAdapter:
    """PersonaMemoryPort backed by PostgresHybridRetrieverAdapter and EmbeddingPort."""

    def __init__(
        self,
        retriever: PostgresHybridRetrieverAdapter,
        embedder: EmbeddingPort,
        *,
        allowed_visibilities: tuple[VisibilityCircle, ...] = ("public",),
    ) -> None:
        self._retriever = retriever
        self._embedder = embedder
        self._allowed_visibilities = allowed_visibilities

    async def search_persona_memory(
        self,
        persona_id: str,
        query: str,
        limit: int,
    ) -> list[RetrievedFact]:
        embeddings = await self._embedder.embed_texts([query])
        if not embeddings:
            return []
        return await self._retriever.search_hybrid(
            HybridSearchQuery(
                persona_id=persona_id,
                query_text=query,
                limit=limit,
                allowed_visibilities=self._allowed_visibilities,
            ),
            embeddings[0],
        )
