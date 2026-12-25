# Error Analysis — HW 8 (Step 1)

Прогон 15 реальных запросов через `POST /personas/plot-2-3/chat/stream` (1 439 чанков в PostgreSQL + `pgvector`: 1 163 `public`, 276 `friends`).

## Выявленные сбои и регрессионные кейсы

1. **`422` при передаче `allowed_visibilities` (`ea-01..ea-14`):**
   - `PersonaChatStreamRequest` использовал `ConfigDict(strict=True)` и `tuple[VisibilityCircle, ...]`, из-за чего валидный JSON-массив `["public"]` отклонялся со статусом `422`.
   - **Исправлено:** заменено на `list[VisibilityCircle]` в `backend/app/personas/router.py`.

2. **Отсутствие порога релевантности и ложный `insufficient_evidence=false` (`ea-10`, `ea-11`, `ea-12`):**
   - На вопросы вне архива (*квантовая электродинамика*, *реактор в Минске*, *CVV карты*) Hybrid RAG возвращал top-5 ближайших векторов без порога релевантности, а `stream_reply` выставлял `insufficient_evidence=false` и прикреплял 5 нерелевантных `cited_fact_ids`.
   - В кейсе `ea-11` модель частично ответила из общих знаний вместо строгого отказа.
   - **Зафиксировано в Golden Dataset:** `na-01`, `na-02`, `na-03`.

3. **Путаница спикеров (автор vs собеседник):**
   - В диалоговых чанках оба участника хранились как `Имя: текст` без указания автора персоны.
   - **Исправлено:** `_detect_author_speaker` определяет автора по `from_id == "user<telegram_id>"` и добавляет роль в `profile.boundaries`.
   - **Зафиксировано в Golden Dataset:** `ec-01`.

4. **Избыточные вызовы тула (`ea-03`, `latency_s=12.92s`):**
   - Модель вызывала `search_persona_memory` 5 раз подряд на один вопрос.
   - Будет отслеживаться через Step/Tool Efficiency метрики в EvalRunner (Шаг 2).
