import hashlib
import json
import threading
import time
from collections.abc import Callable, Sequence
from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict
from sqlalchemy import Column, Float, MetaData, String, Table, Text, delete, select
from sqlalchemy.engine import Engine

from app.personas.application import LLMPort, LLMResponse
from app.personas.domain import AgentMessage, ToolCallRequest, ToolSpec


class CachedLLMEntry(BaseModel):
    """Serialized LLMResponse cached with expiration timestamp."""

    model_config = ConfigDict(frozen=True)

    content: str
    tool_calls: tuple[ToolCallRequest, ...] = ()
    tokens_used: int
    expires_at: float


class ResponseCacheBackend(Protocol):
    """Storage backend for Exact Response Cache with TTL."""

    def get(self, key: str) -> CachedLLMEntry | None: ...

    def set(self, key: str, entry: CachedLLMEntry) -> None: ...


class InMemoryTTLCache:
    """Thread-safe in-memory TTL cache."""

    def __init__(self, *, clock_fn: Callable[[], float] = time.time) -> None:
        self._clock_fn = clock_fn
        self._lock = threading.Lock()
        self._store: dict[str, CachedLLMEntry] = {}

    def get(self, key: str) -> CachedLLMEntry | None:
        now = self._clock_fn()
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            if entry.expires_at <= now:
                del self._store[key]
                return None
            return entry

    def set(self, key: str, entry: CachedLLMEntry) -> None:
        with self._lock:
            self._store[key] = entry


_CACHE_METADATA = MetaData()
_LLM_CACHE_TABLE = Table(
    "llm_response_cache",
    _CACHE_METADATA,
    Column("cache_key", String(64), primary_key=True),
    Column("payload_json", Text, nullable=False),
    Column("expires_at", Float, nullable=False),
)


class SqlAlchemyTTLCache:
    """SQLAlchemy-backed persistent TTL cache (PostgreSQL in prod, SQLite in tests)."""

    def __init__(
        self,
        engine: Engine,
        *,
        clock_fn: Callable[[], float] = time.time,
    ) -> None:
        self._engine = engine
        self._clock_fn = clock_fn
        _CACHE_METADATA.create_all(self._engine)

    def get(self, key: str) -> CachedLLMEntry | None:
        now = self._clock_fn()
        with self._engine.begin() as conn:
            row = conn.execute(
                select(_LLM_CACHE_TABLE.c.payload_json, _LLM_CACHE_TABLE.c.expires_at).where(
                    _LLM_CACHE_TABLE.c.cache_key == key
                )
            ).first()
            if row is None:
                return None
            payload_json, expires_at = row
            if float(expires_at) <= now:
                conn.execute(
                    delete(_LLM_CACHE_TABLE).where(_LLM_CACHE_TABLE.c.cache_key == key)
                )
                return None
            return CachedLLMEntry.model_validate_json(str(payload_json))

    def set(self, key: str, entry: CachedLLMEntry) -> None:
        payload_json = entry.model_dump_json()
        with self._engine.begin() as conn:
            conn.execute(
                delete(_LLM_CACHE_TABLE).where(_LLM_CACHE_TABLE.c.cache_key == key)
            )
            conn.execute(
                _LLM_CACHE_TABLE.insert().values(
                    cache_key=key,
                    payload_json=payload_json,
                    expires_at=entry.expires_at,
                )
            )


def _normalize_text(text: str) -> str:
    return " ".join(text.split())


def build_exact_cache_key(
    *,
    messages: Sequence[AgentMessage],
    tools: Sequence[ToolSpec] = (),
    model: str,
    prompt_version: str,
    context_hash: str,
    tenant_id: str,
) -> str:
    """Compute SHA-256 key from (normalized_prompt, model, prompt_version, context_hash, tenant_id)."""
    normalized_messages = [
        {"role": m.role, "content": _normalize_text(m.content)}
        for m in messages
    ]
    tool_names = sorted(t.name for t in tools)
    canonical = json.dumps(
        {
            "prompt": normalized_messages,
            "tools": tool_names,
            "model": model,
            "prompt_version": prompt_version,
            "context_hash": context_hash,
            "tenant_id": tenant_id,
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class CachingLLMAdapter:
    """LLMPort decorator providing Exact Response Cache with TTL for deterministic (temperature==0) calls."""

    def __init__(
        self,
        inner: LLMPort,
        *,
        backend: ResponseCacheBackend | None = None,
        model_name: str = "unknown",
        prompt_version: str = "v1",
        context_hash: str = "",
        tenant_id: str = "default",
        temperature: float = 0.0,
        ttl_seconds: float = 300.0,
        clock_fn: Callable[[], float] = time.time,
    ) -> None:
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive")
        self._inner = inner
        self._backend: ResponseCacheBackend = (
            backend if backend is not None else InMemoryTTLCache(clock_fn=clock_fn)
        )
        self._model_name = model_name
        self._prompt_version = prompt_version
        self._context_hash = context_hash
        self._tenant_id = tenant_id
        self._temperature = temperature
        self._ttl_seconds = ttl_seconds
        self._clock_fn = clock_fn
        self._lock = threading.Lock()
        self._cache_hits = 0
        self.last_usage: dict[str, Any] | None = None

    @property
    def cache_hits(self) -> int:
        with self._lock:
            return self._cache_hits

    async def complete(
        self,
        messages: Sequence[AgentMessage],
        tools: Sequence[ToolSpec],
    ) -> LLMResponse:
        is_deterministic = self._temperature == 0.0
        cache_key = (
            build_exact_cache_key(
                messages=messages,
                tools=tools,
                model=self._model_name,
                prompt_version=self._prompt_version,
                context_hash=self._context_hash,
                tenant_id=self._tenant_id,
            )
            if is_deterministic
            else None
        )

        if cache_key is not None:
            cached = self._backend.get(cache_key)
            if cached is not None:
                with self._lock:
                    self._cache_hits += 1
                    hits = self._cache_hits
                self.last_usage = {
                    "model": self._model_name,
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "cached_tokens": cached.tokens_used,
                    "cost_usd": 0.0,
                    "cache_hit": True,
                    "cache_hits": hits,
                    "finish_reason": "cache_hit",
                    "fallback_used": False,
                }
                return LLMResponse(
                    content=cached.content,
                    tool_calls=cached.tool_calls,
                    tokens_used=cached.tokens_used,
                )

        response = await self._inner.complete(messages, tools)

        inner_usage = getattr(self._inner, "last_usage", None)
        base_usage = dict(inner_usage) if isinstance(inner_usage, dict) else {"model": self._model_name}
        base_usage["cache_hit"] = False
        base_usage["cache_hits"] = self.cache_hits
        self.last_usage = base_usage

        if cache_key is not None:
            entry = CachedLLMEntry(
                content=response.content,
                tool_calls=response.tool_calls,
                tokens_used=response.tokens_used,
                expires_at=self._clock_fn() + self._ttl_seconds,
            )
            self._backend.set(cache_key, entry)

        return response
