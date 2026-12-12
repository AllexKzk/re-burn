# Archive Distillation, Noise Filtering & Model Distillation

This note documents two complementary distillation concepts for RE:BURN's Persona Clone pipeline:
1. **Pre-RAG Archive Distillation & Noise Filtering** (data-level, before embedding/indexing)
2. **Model / Knowledge Distillation** (model-level, post-Week 4 evals for cost and latency)

---

## 1. Pre-RAG Archive Distillation & Noise Filtering

### Problem
Raw chat exports (e.g., Telegram/WhatsApp) contain high volumes of low-signal messages: repeated daily greetings ("good morning", "ok", "haha"), sticker/media placeholders, and fragmented single-line turns. Embedding every raw message directly into `pgvector` inflates storage, dilutes retrieval precision, and increases token/embedding costs.

### Pipeline Position & Privacy Guardrail
Per `AGENTS.md` and `docs/adr/0001-architecture-and-ai-boundary.md`, **PII redaction always runs first** before any chunking, distillation, embedding, or LLM extraction:

```text
Raw Chat Archive
  -> PII Scrubber (RedactedChunk)
  -> Pre-RAG Archive Distillation & Noise Filtering
       1. Session Chunking (group messages by time-gap / conversation window)
       2. Routine Greeting & Filler Deduplication
       3. Optional Batch Fact & Reaction Extraction (structured memories + emotional reactions)
  -> EmbeddingPort -> pgvector (indexed memories & chunks)
```

### Core Stages
1. **Session Chunking**
   - Group contiguous `RedactedChunk` messages into coherent conversational sessions (e.g., bounded by inactivity gaps and max token/message windows) instead of embedding isolated single lines.
   - Preserves conversational context (question + response + emotional tone) for downstream retrieval.

2. **Routine Greeting & Noise Deduplication**
   - Filter or collapse repetitive, low-information turns (e.g., standalone greetings, acknowledgments, duplicate media stubs) before calling `EmbeddingPort`.
   - Keep at most representative style samples if needed for tone extraction (`PersonaExtractorPort`), while preventing `pgvector` from being flooded with near-duplicate vectors.

3. **Optional Batch Fact & Reaction Extraction**
   - Optionally run an offline batch extraction pass over distilled sessions to produce:
     - **Biographical facts** (events, preferences, relationships, milestones)
     - **Behavioral / emotional reactions** (how the person responds in specific situations)
   - Store extracted items with provenance/chunk references so `EmbeddingPort` indexes high-signal, self-contained memory units into `pgvector` alongside session chunks.

### When
- **Before/during Hybrid RAG (`pgvector`) ingestion** — incrementally as archive ingestion matures, without changing the `EmbeddingPort` or `PersonaChatPort` boundaries.

---

## 2. Model / Knowledge Distillation (Post-Week 4 Evals)

### What Will Be Distilled
- **Teacher**: Large frontier LLM used for `PersonaExtractorPort` (style/boundary extraction) and `PersonaChatPort` (grounded persona chat with tool calling).
- **Student**: Smaller, faster, lower-cost models fine-tuned or distilled on curated, PII-redacted input/output pairs and reasoning traces.

### Why
- **Cost**: Reduce per-message inference cost for high-volume memorial chat and batch archive processing.
- **Latency**: Improve time-to-first-token (TTFT) and overall SSE response speed for interactive 3D memorial chat.

### When
- **Post-Week 4 Evals**: Only after Week 4–5 evaluation datasets, `JudgeEvaluatorPort` rubrics, and `deepeval` / trace baselines are established, ensuring student models meet grounding (`cited_fact_ids`) and boundary-adherence thresholds without regression.
