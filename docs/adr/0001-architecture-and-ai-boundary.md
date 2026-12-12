# ADR 0001: Modular Monolith Layering and AI Boundary (Ports & Adapters)

Status: Accepted

## Context

### Текущая структура проекта

Репозиторий **RE:BURN** организован как модульный монолит (`backend/` на Python 3.11+ / FastAPI / Pydantic v2 / `uv`, `frontend/` на Vue 3 / TypeScript / Vite / Pinia, инфраструктура в `compose.yml` с PostgreSQL + `pgvector`):

- `backend/app/main.py` — HTTP-граница FastAPI, валидация входных DTO (`PlotUpdate`) и маппинг доменных/инфраструктурных ошибок в HTTP-коды.
- `backend/app/cemetery/valuation.py` — чистая доменная логика расчёта стоимости участков без зависимостей от HTTP и БД.
- `backend/app/cemetery/storage.py` — слой работы с PostgreSQL (инициализация схемы, атомарное чтение и пересчёт сетки).
- `frontend/` — клиентское приложение (сейчас hello-world / базовая сетка, далее 3D-сцена `cemetery3d`, модуль `persona`, модуль `wills`).

### Внешние зависимости и AI-компоненты на Неделях 3–4

Согласно [дорожной карте](../../context/project_plan.md) и [архитектурному описанию](../../context/architecture.md), на Неделях 3–4 в проекте появляются следующие внешние зависимости и AI-компоненты (в первую очередь в домене `personas` и в общем слое `core`):

1. **Неделя 3 — LLM API, PII Redaction и Hybrid RAG:**
   - **Cloud LLM API** (OpenAI / Anthropic Claude / Google Gemini) со **Structured Outputs (JSON Schema)** для извлечения стиля речи, тона и границ персоны из экспортированных архивов Telegram/WhatsApp.
   - **Embeddings API** (или локальная/облачная модель эмбеддингов) для векторизации очищенных от PII фрагментов переписки.
   - **Hybrid RAG** на базе PostgreSQL + `pgvector` (векторный поиск + полнотекстовый поиск `tsvector` / `pg_trgm` + reranking).
   - **PII Scrubber** — обязательный этап очистки сырых логов от телефонов, паролей, банковских реквизитов и третьих лиц *до* чанкинга, эмбеддинга и передачи в LLM.
2. **Неделя 4 — Агенты, Tool Calling, MCP и Evals:**
   - Многошаговый агентный цикл с **Tool Calling** и **MCP** (Model Context Protocol) для обращения к биографической памяти и контексту участка кладбища.
   - Набор сценариев оценки (15–20 тест-кейсов) и автоматические **Evals** (детерминированные проверки + **LLM-as-a-Judge** через `deepeval` / судью-модель).

Без явной границы между доменной логикой и AI-инфраструктурой эти зависимости быстро протекут в бизнес-правила, усложнят тестирование без платных сетевых вызовов и сделают невозможной быструю смену провайдера или fallback моделей (Неделя 5).

---

## Decision

### 1. Разделение слоёв внутри модульного монолита

Каждый backend-домен (`cemetery`, `personas`, `wills`) и общий модуль `core` разделяются на три чётких слоя (Ports & Adapters / Clean Layering) с однонаправленным правилом зависимостей (`infrastructure -> application -> domain`):

1. **`domain/` (чистое ядро):**
   - Доменные модели, инварианты, чистые вычисления и правила безопасности (например, формула оценки в `cemetery/valuation.py`, правила детекции/маскирования PII, инварианты границ персоны и состояния Dead Man's Switch).
   - **Запрещено** импортировать FastAPI, SQLAlchemy, HTTP-клиенты и любые LLM/MCP SDK.
2. **`application/` (сценарии использования и порты):**
   - Сервисы-оркестраторы use cases (например: импорт архива -> PII-очистка -> извлечение профиля -> сохранение чанков; генерация ответа клона через Hybrid RAG).
   - Определяет **контракты-порты** (`typing.Protocol`) для хранилищ, AI-провайдеров и внешних инструментов, оперируя только доменными/application DTO (Pydantic v2 / dataclasses).
   - Междоменное взаимодействие (`cemetery` <-> `personas` <-> `wills`) идёт исключительно через application-сервисы и DTO, без прямого импорта чужих ORM-моделей.
3. **`infrastructure/` (адаптеры):**
   - Реализации портов: FastAPI-роутеры, репозитории PostgreSQL + `pgvector`, адаптеры конкретных LLM SDK (OpenAI / Anthropic / Gemini / Ollama), MCP-клиенты/серверы, обёртки наблюдаемости (Langfuse / OpenTelemetry).

### 2. Контракт-порты (`Protocol`) для будущего AI-модуля

Доменная и application-логика не зависят от конкретного LLM SDK. Все вызовы моделей, эмбеддингов и LLM-судьи выполняются через `typing.Protocol`, проверяемые `mypy` в strict-режиме:

```python
from typing import Protocol
from pydantic import BaseModel


class RedactedChunk(BaseModel):
    chunk_id: str
    text: str
    speaker: str


class PersonaProfile(BaseModel):
    tone: str
    vocabulary_notes: list[str]
    boundaries: list[str]


class RetrievedFact(BaseModel):
    fact_id: str
    content: str
    score: float


class PersonaReply(BaseModel):
    text: str
    cited_fact_ids: list[str]
    tool_calls_made: list[str]


class PersonaExtractorPort(Protocol):
    """Extracts structured persona style and boundaries from PII-redacted chunks."""

    async def extract_profile(self, chunks: list[RedactedChunk]) -> PersonaProfile: ...


class EmbeddingPort(Protocol):
    """Generates vector embeddings for redacted text chunks and queries."""

    async def embed_texts(self, texts: list[str]) -> list[list[float]]: ...


class PersonaChatPort(Protocol):
    """Generates a grounded persona reply given profile, retrieved facts, and query."""

    async def generate_reply(
        self,
        profile: PersonaProfile,
        facts: list[RetrievedFact],
        user_message: str,
    ) -> PersonaReply: ...


class JudgeEvaluatorPort(Protocol):
    """Evaluates persona grounding and boundary adherence for Week 4 evals."""

    async def evaluate_reply(
        self,
        profile: PersonaProfile,
        facts: list[RetrievedFact],
        user_message: str,
        reply: PersonaReply,
    ) -> float: ...
```

Конкретные провайдеры (например, `OpenAIPersonaChatAdapter`, `AnthropicPersonaChatAdapter`, `OllamaEmbeddingAdapter` или `FakePersonaChatAdapter` для тестов) реализуют эти протоколы в слое `infrastructure/` и внедряются через DI на уровне сборки FastAPI-приложения.

---

## Consequences

### Плюсы

- **Независимость от вендора и fallback-модели:** Переключение между OpenAI, Claude, Gemini или локальной Ollama (а также настройка fallback-цепочки на Неделе 5) локализовано в адаптерах `infrastructure/` и не затрагивает домен или API-роуты.
- **Детерминированное тестирование без сети:** В `pytest` (unit и `httpx.AsyncClient` API-тестах) вместо реальных платных LLM-запросов подставляются лёгкие in-memory реализации протоколов, что соответствует инвариантам репозитория и ускоряет `make check`.
- **Гарантированное соблюдение PII- и security-границ:** Поскольку `PersonaExtractorPort` и `EmbeddingPort` принимают типизированные `RedactedChunk`, обойти шаг PII-очистки на уровне типов и application-пайплайна значительно сложнее.
- **Строгая типизация:** `mypy` в strict-режиме проверяет совместимость адаптеров и application-сервисов на этапе статического анализа.

### Компромиссы (Trade-offs)

- **Дополнительный маппинг и шаблонный код:** Приходится поддерживать отдельные application DTO и маппинг в форматы конкретных LLM SDK (JSON Schema для Structured Outputs, форматы tool calling).
- **Риск наименьшего общего знаменателя:** Специфичные возможности отдельных провайдеров (например, native prompt caching или особенности streaming/tool-use) приходится либо инкапсулировать внутри адаптера, либо явно отражать в расширении контракта порта.
- **Косвенность при отладке:** Дополнительный слой абстракции требует аккуратного прокидывания correlation/trace ID в адаптеры (для Langfuse / OpenTelemetry), чтобы не терять контекст запроса.

---

## Rejected Alternatives

1. **Прямые вызовы LLM SDK внутри FastAPI-роутов или доменных сервисов** (импорт `openai` / `anthropic` / `google-genai` напрямую в `personas/services.py` или `main.py`).
   - *Почему отказались:* Жёстко привязывает бизнес-логику и проверку PII/границ к одному провайдеру, вынуждает использовать хрупкий monkeypatching HTTP-клиентов в тестах и усложняет добавление fallback-моделей. Coding-агентам запрещается импортировать LLM SDK за пределами `infrastructure/`.
2. **Использование тяжёлых универсальных AI-фреймворков (например, LangChain / LlamaIndex) как основы доменного слоя или преждевременное выделение микросервисов.**
   - *Почему отказались:* Микросервисы создают лишние накладные расходы на сеть, деплой и консистентность данных в рамках 5-недельного MVP, а скрытые цепочки фреймворков ухудшают контроль над промптами, JSON Schema, строгой типизацией (`mypy`) и усложняют изолированное тестирование.
