from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ModelPricing:
    """Per-1M-token USD pricing for an LLM model."""

    input_per_1m_usd: float
    output_per_1m_usd: float
    cached_input_per_1m_usd: float = 0.0


DEFAULT_MODEL_PRICING: dict[str, ModelPricing] = {
    "google/gemini-2.5-flash": ModelPricing(
        input_per_1m_usd=0.15,
        output_per_1m_usd=0.60,
        cached_input_per_1m_usd=0.0375,
    ),
    "google/gemini-2.5-pro": ModelPricing(
        input_per_1m_usd=1.25,
        output_per_1m_usd=10.00,
        cached_input_per_1m_usd=0.3125,
    ),
    "openai/gpt-4o-mini": ModelPricing(
        input_per_1m_usd=0.15,
        output_per_1m_usd=0.60,
        cached_input_per_1m_usd=0.075,
    ),
    "openai/gpt-4o": ModelPricing(
        input_per_1m_usd=2.50,
        output_per_1m_usd=10.00,
        cached_input_per_1m_usd=1.25,
    ),
    "anthropic/claude-3.5-sonnet": ModelPricing(
        input_per_1m_usd=3.00,
        output_per_1m_usd=15.00,
        cached_input_per_1m_usd=0.30,
    ),
}


def resolve_model_pricing(
    model: str,
    pricing_table: dict[str, ModelPricing] | None = None,
) -> ModelPricing | None:
    """Look up pricing by exact model ID or normalized suffix (without provider prefix)."""
    table = pricing_table if pricing_table is not None else DEFAULT_MODEL_PRICING
    if model in table:
        return table[model]
    if "/" in model:
        short_name = model.split("/", 1)[1]
        for key, pricing in table.items():
            if key.endswith(f"/{short_name}"):
                return pricing
    return None


def estimate_llm_cost_usd(
    model: str,
    *,
    input_tokens: int,
    output_tokens: int,
    cached_tokens: int = 0,
    pricing_table: dict[str, ModelPricing] | None = None,
) -> float:
    """Estimate USD cost for a single LLM call, accounting for cached prompt tokens."""
    pricing = resolve_model_pricing(model, pricing_table=pricing_table)
    if pricing is None:
        return 0.0

    safe_input = max(0, input_tokens)
    safe_cached = min(max(0, cached_tokens), safe_input)
    billable_input = safe_input - safe_cached
    safe_output = max(0, output_tokens)

    cost = (
        (billable_input * pricing.input_per_1m_usd)
        + (safe_cached * pricing.cached_input_per_1m_usd)
        + (safe_output * pricing.output_per_1m_usd)
    ) / 1_000_000.0
    return round(cost, 8)
