from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import SecretStr
from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError

from app.adapters.llm import (
    LLMClientError,
    OpenAICompatibleEmbeddingAdapter,
    OpenAICompatibleLLMClient,
    OpenAICompatiblePersonaChatAdapter,
)
from app.core.config import load_settings, redact_secrets
from app.personas.application import (
    ArchiveIndexingReport,
    EmbeddingPort,
    PersonaArchiveIndexer,
    PersonaChatPort,
    PersonaProfile,
    PersonaReply,
    RetrieverPort,
)
from app.personas.domain import (
    ArchiveIngestInput,
    HybridSearchQuery,
    RetrievedFact,
    VisibilityCircle,
    parse_telegram_export,
)
from app.personas.postgres_rag import (
    DEFAULT_EMBEDDING_DIM,
    PostgresHybridRetrieverAdapter,
)

_VISIBILITY_CIRCLES: dict[str, VisibilityCircle] = {
    "public": "public",
    "family": "family",
    "friends": "friends",
    "colleagues": "colleagues",
}
_DEFAULT_ARCHIVE_PATH = (
    Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "telegram_persona_export.json"
)


@dataclass(frozen=True)
class CircleIndexSummary:
    """Summary of one indexed archive slice."""

    persona_id: str
    visibility: VisibilityCircle
    result: ArchiveIndexingReport


@dataclass(frozen=True)
class DemoVerificationResult:
    """Structured output and formatted Markdown log from a Hybrid RAG verification run."""

    indexed_summaries: tuple[CircleIndexSummary, ...]
    hybrid_hits: tuple[RetrievedFact, ...]
    family_isolated_hits: tuple[RetrievedFact, ...]
    family_allowed_hits: tuple[RetrievedFact, ...]
    grounded_reply: PersonaReply
    abstention_reply: PersonaReply
    markdown: str


def _as_visibility(raw: str) -> VisibilityCircle:
    circle = _VISIBILITY_CIRCLES.get(raw)
    if circle is None:
        raise ValueError(f"Unsupported visibility circle: {raw!r}")
    return circle


def load_archive_specs(archive_path: Path, *, persona_id: str) -> list[ArchiveIngestInput]:
    """Load a Telegram Desktop result.json (and optional multi-circle fixture sections)."""
    payload: dict[str, Any] = json.loads(archive_path.read_text(encoding="utf-8"))
    archives = [parse_telegram_export(payload, persona_id=persona_id, visibility="public")]

    circle_archives = payload.get("circle_archives")
    if isinstance(circle_archives, dict):
        for circle_name, circle_payload in circle_archives.items():
            if isinstance(circle_payload, dict):
                archives.append(
                    parse_telegram_export(
                        circle_payload,
                        persona_id=persona_id,
                        visibility=_as_visibility(str(circle_name)),
                    )
                )

    distractor_archives = payload.get("distractor_archives")
    if isinstance(distractor_archives, dict):
        for other_persona_id, circles in distractor_archives.items():
            if not isinstance(circles, dict):
                continue
            for circle_name, circle_payload in circles.items():
                if isinstance(circle_payload, dict):
                    archives.append(
                        parse_telegram_export(
                            circle_payload,
                            persona_id=str(other_persona_id),
                            visibility=_as_visibility(str(circle_name)),
                        )
                    )
    return archives


def _format_hits_section(title: str, hits: Sequence[RetrievedFact]) -> list[str]:
    lines = [f"### {title}", ""]
    if not hits:
        lines.append("- _(0 retrieved chunks)_")
        lines.append("")
        return lines
    for hit in hits:
        preview = hit.content.replace("\n", " ")[:140]
        lines.append(
            f"- `chunk_id={hit.fact_id}` | `persona_id={hit.persona_id}` | "
            f"`visibility={hit.visibility}` | `score={hit.score:.4f}` — {preview}"
        )
    lines.append("")
    return lines


def _format_reply_section(title: str, reply: PersonaReply) -> list[str]:
    lines = [
        f"### {title}",
        "",
        f"- `insufficient_evidence={reply.insufficient_evidence}`",
        f"- `text`: {reply.text}",
    ]
    if not reply.citations:
        lines.append("- `citations`: `[]`")
    else:
        lines.append("- `citations`:")
        for citation in reply.citations:
            lines.append(f"  - `{citation.chunk_id}`: \"{citation.quote}\"")
    lines.append("")
    return lines


def _build_markdown_report(
    *,
    persona_id: str,
    indexed_summaries: Sequence[CircleIndexSummary],
    hybrid_query: str,
    hybrid_hits: Sequence[RetrievedFact],
    isolated_query: str,
    family_isolated_hits: Sequence[RetrievedFact],
    family_allowed_hits: Sequence[RetrievedFact],
    grounded_reply: PersonaReply,
    abstention_reply: PersonaReply,
) -> str:
    lines: list[str] = [
        "# Hybrid RAG & Grounded Citations Verification Log",
        "",
        f"Target persona: `{persona_id}`",
        "",
        "## 1. Archive Ingestion & Circle-Scoped Indexing",
        "",
    ]
    for item in indexed_summaries:
        res = item.result
        lines.append(
            f"- `{item.persona_id}` (`{item.visibility}`): "
            f"total={res.total_chunks}, indexed={res.indexed_chunks}, "
            f"skipped={res.skipped_unchanged}, deleted_stale={res.deleted_stale}"
        )
    lines.extend(["", "## 2. Hybrid Search (RRF) & Dual Pre-filtering", ""])
    lines.extend(_format_hits_section(f"Public Hybrid Query: `{hybrid_query}`", hybrid_hits))
    lines.extend(
        _format_hits_section(
            f"Isolation Check (`allowed_visibilities=('public',)`): `{isolated_query}`",
            family_isolated_hits,
        )
    )
    lines.extend(
        _format_hits_section(
            f"Authorized Circle (`allowed_visibilities=('public', 'family')`): `{isolated_query}`",
            family_allowed_hits,
        )
    )
    lines.extend(["## 3. Grounded Generation & Abstention", ""])
    lines.extend(_format_reply_section("Grounded Reply (Verified Citations)", grounded_reply))
    lines.extend(_format_reply_section("Abstention Reply (Right to Not Know)", abstention_reply))
    return "\n".join(lines)


async def run_hybrid_rag_demo(
    *,
    archive_path: Path,
    embedder: EmbeddingPort,
    retriever: RetrieverPort,
    chat_adapter: PersonaChatPort,
    persona_id: str = "mikhail-voronov",
) -> DemoVerificationResult:
    """Execute ingestion, hybrid search, pre-filtering, grounded citation, and abstention checks."""
    archives = load_archive_specs(archive_path, persona_id=persona_id)
    indexer = PersonaArchiveIndexer(embedder=embedder, retriever=retriever)
    indexed_summaries: list[CircleIndexSummary] = []
    for archive in archives:
        result = await indexer.index_archive(archive)
        indexed_summaries.append(
            CircleIndexSummary(
                persona_id=archive.persona_id,
                visibility=archive.visibility,
                result=result,
            )
        )

    hybrid_query = "Какой генератор KRONOS-47 и магнитофон Revox-B77 использовались?"
    isolated_query = "SN-8841-KZ"
    query_vectors = await embedder.embed_texts([hybrid_query, isolated_query])

    hybrid_hits = await retriever.search_hybrid(
        HybridSearchQuery(
            persona_id=persona_id,
            query_text=hybrid_query,
            limit=5,
            allowed_visibilities=("public",),
        ),
        query_embedding=query_vectors[0],
    )
    family_isolated_hits = await retriever.search_hybrid(
        HybridSearchQuery(
            persona_id=persona_id,
            query_text=isolated_query,
            limit=5,
            allowed_visibilities=("public",),
        ),
        query_embedding=query_vectors[1],
    )
    family_allowed_hits = await retriever.search_hybrid(
        HybridSearchQuery(
            persona_id=persona_id,
            query_text=isolated_query,
            limit=5,
            allowed_visibilities=("public", "family"),
        ),
        query_embedding=query_vectors[1],
    )

    profile = PersonaProfile(
        tone="thoughtful, precise, warm",
        vocabulary_notes=["precise technical terminology", "concise Russian phrasing"],
        boundaries=["Only state facts grounded in retrieved archive chunks."],
    )
    grounded_reply = await chat_adapter.generate_reply(
        profile,
        list(hybrid_hits),
        "Какой опорный генератор KRONOS-47 и магнитофон использовались?",
    )
    abstention_facts = [
        hit for hit in family_isolated_hits if isolated_query.lower() in hit.content.lower()
    ]
    abstention_reply = await chat_adapter.generate_reply(
        profile,
        abstention_facts,
        "Какой серийный номер телескопа SN-8841-KZ указан в семейном архиве?",
    )

    markdown = _build_markdown_report(
        persona_id=persona_id,
        indexed_summaries=indexed_summaries,
        hybrid_query=hybrid_query,
        hybrid_hits=hybrid_hits,
        isolated_query=isolated_query,
        family_isolated_hits=family_isolated_hits,
        family_allowed_hits=family_allowed_hits,
        grounded_reply=grounded_reply,
        abstention_reply=abstention_reply,
    )
    return DemoVerificationResult(
        indexed_summaries=tuple(indexed_summaries),
        hybrid_hits=tuple(hybrid_hits),
        family_isolated_hits=tuple(family_isolated_hits),
        family_allowed_hits=tuple(family_allowed_hits),
        grounded_reply=grounded_reply,
        abstention_reply=abstention_reply,
        markdown=markdown,
    )


def _parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run live Hybrid RAG & Grounded Citations demo.")
    parser.add_argument("--archive", type=Path, default=_DEFAULT_ARCHIVE_PATH)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--persona-id", type=str, default="mikhail-voronov")
    parser.add_argument("--embedding-dim", type=int, default=DEFAULT_EMBEDDING_DIM)
    parser.add_argument(
        "--embedding-model",
        type=str,
        default=os.getenv("EMBEDDING_MODEL") or "openai/text-embedding-3-small",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for live PostgreSQL pgvector + LLM Hybrid RAG verification."""
    args = _parse_args(argv)
    settings = load_settings()
    db_url = os.getenv("REBURN_TEST_POSTGRES_URL") or settings.database_url.get_secret_value()
    if not db_url or db_url == "postgresql+psycopg://":
        print("ERROR: Set DATABASE_URL or REBURN_TEST_POSTGRES_URL to run live verification.", file=sys.stderr)
        return 1
    if settings.llm_api_key is None:
        print("ERROR: Set LLM_API_KEY to run live embedding and chat verification.", file=sys.stderr)
        return 1

    secrets_to_mask: list[str | SecretStr | None] = [settings.llm_api_key, settings.database_url, db_url]
    engine = None
    try:
        engine = create_engine(db_url)
        retriever = PostgresHybridRetrieverAdapter(engine, embedding_dim=args.embedding_dim)
        embedder = OpenAICompatibleEmbeddingAdapter(
            base_url=settings.llm_base_url,
            api_key=settings.llm_api_key,
            model=args.embedding_model,
            dimensions=args.embedding_dim,
            timeout_seconds=settings.llm_timeout_seconds,
        )
        llm_client = OpenAICompatibleLLMClient(
            base_url=settings.llm_base_url,
            api_key=settings.llm_api_key,
            model=settings.llm_model,
            timeout_seconds=settings.llm_timeout_seconds,
        )
        chat_adapter = OpenAICompatiblePersonaChatAdapter(llm_client)
        result = asyncio.run(
            run_hybrid_rag_demo(
                archive_path=args.archive,
                embedder=embedder,
                retriever=retriever,
                chat_adapter=chat_adapter,
                persona_id=args.persona_id,
            )
        )
    except (LLMClientError, OSError, RuntimeError, SQLAlchemyError, ValueError) as exc:
        safe_msg = redact_secrets(str(exc), secrets_to_mask)
        print(f"ERROR: Live Hybrid RAG verification failed: {safe_msg}", file=sys.stderr)
        return 1
    finally:
        if engine is not None:
            engine.dispose()

    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(result.markdown + "\n", encoding="utf-8")
    print(result.markdown)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
