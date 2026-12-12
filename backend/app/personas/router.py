import json
from collections.abc import AsyncIterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.adapters.llm.client import LLMClientError, OpenAICompatibleLLMClient
from app.adapters.llm.personas import OpenAICompatiblePersonaChatAdapter
from app.core.config import load_settings, redact_secrets
from app.personas.application import (
    PersonaChatPort,
    PersonaProfile,
    PersonaStructuredOutputError,
    PersonaToolDispatcher,
)
from app.personas.domain import (
    MAX_CHAT_QUERY_CHARS,
    PersonaChatQuery,
    RetrievedFact,
    scrub_pii,
)
from app.personas.infrastructure import (
    FakePersonaChatAdapter,
    FakePersonaMemoryAdapter,
    FakePersonaReactionsAdapter,
)

router = APIRouter(prefix="/personas", tags=["personas"])

_DEFAULT_PROFILE = PersonaProfile(
    tone="warm",
    vocabulary_notes=["grounded conversational tone"],
    boundaries=["Stay grounded in retrieved facts"],
)


class PersonaChatStreamRequest(BaseModel):
    """Request body for streaming persona chat."""

    model_config = ConfigDict(extra="forbid", strict=True)

    user_message: str = Field(min_length=1, max_length=MAX_CHAT_QUERY_CHARS)


def get_persona_chat_port() -> PersonaChatPort:
    """Resolve the PersonaChatPort implementation from application settings."""
    settings = load_settings()
    if settings.llm_api_key is None:
        return FakePersonaChatAdapter()
    client = OpenAICompatibleLLMClient(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        timeout_seconds=settings.llm_timeout_seconds,
    )
    dispatcher = PersonaToolDispatcher(
        memory_port=FakePersonaMemoryAdapter(),
        reactions_port=FakePersonaReactionsAdapter(),
    )
    return OpenAICompatiblePersonaChatAdapter(client, tool_dispatcher=dispatcher)


def _format_sse(payload: dict[str, Any]) -> str:
    """Serialize a structured event payload as a single SSE data frame."""
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


def _chunk_text(text: str, chunk_size: int = 24) -> list[str]:
    """Split reply text into deterministic non-empty chunks for SSE token streaming."""
    return [text[i : i + chunk_size] for i in range(0, len(text), chunk_size)] or [text]


def _sanitize_error_detail(exc: Exception) -> str:
    """Redact configured secrets and PII/credentials from streamed error details."""
    settings = load_settings()
    masked = redact_secrets(str(exc), [settings.llm_api_key, settings.database_url])
    return scrub_pii(masked)[:300] or "Chat streaming failed"


@router.post("/{persona_id}/chat/stream")
async def stream_persona_chat(
    persona_id: str,
    body: PersonaChatStreamRequest,
    chat_port: Annotated[PersonaChatPort, Depends(get_persona_chat_port)],
) -> StreamingResponse:
    """Stream persona chat status, tool_call, delta, and completion events as SSE."""
    try:
        query = PersonaChatQuery(persona_id=persona_id, user_message=body.user_message)
    except ValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=[{"loc": list(err["loc"]), "msg": err["msg"], "type": err["type"]} for err in exc.errors()],
        ) from exc

    async def event_generator() -> AsyncIterator[str]:
        yield _format_sse({"type": "status", "status": "thinking"})
        facts: list[RetrievedFact] = []
        try:
            if isinstance(chat_port, OpenAICompatiblePersonaChatAdapter):
                async for event in chat_port.stream_reply(
                    _DEFAULT_PROFILE,
                    facts,
                    query.user_message,
                    persona_id=query.persona_id,
                ):
                    yield _format_sse(event)
                return

            reply = await chat_port.generate_reply(_DEFAULT_PROFILE, facts, query.user_message)
        except (LLMClientError, PersonaStructuredOutputError, ValidationError, ValueError, RuntimeError, OSError) as exc:
            yield _format_sse({"type": "error", "detail": _sanitize_error_detail(exc)})
            return
        for tool_name in reply.tool_calls_made:
            yield _format_sse({"type": "tool_call", "tool": tool_name})
        for chunk in _chunk_text(reply.text):
            yield _format_sse({"type": "delta", "delta": chunk})
        yield _format_sse(
            {
                "type": "done",
                "reply": {
                    "text": reply.text,
                    "cited_fact_ids": reply.cited_fact_ids,
                    "tool_calls_made": reply.tool_calls_made,
                },
            }
        )

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
