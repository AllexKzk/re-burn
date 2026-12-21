import asyncio
import json

import httpx2
import pytest
from pydantic import SecretStr

from app.adapters.llm import (
    LLMEmptyResponseError,
    LLMNonRetryableError,
    OpenAICompatibleEmbeddingAdapter,
)
from app.personas.application import EmbeddingPort


def test_openai_compatible_embedding_adapter_satisfies_port_and_preserves_order() -> None:
    captured_requests: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        captured_requests.append(request)
        return httpx2.Response(
            200,
            json={
                "model": "openai/text-embedding-3-small",
                "data": [
                    {"object": "embedding", "index": 1, "embedding": [0.4, 0.5, 0.6]},
                    {"object": "embedding", "index": 0, "embedding": [0.1, 0.2, 0.3]},
                ],
                "usage": {"prompt_tokens": 6, "total_tokens": 6},
            },
        )

    adapter: EmbeddingPort = OpenAICompatibleEmbeddingAdapter(
        base_url="https://openrouter.ai/api/v1",
        api_key=SecretStr("sk-embed-test"),
        dimensions=3,
        transport=httpx2.MockTransport(handler),
    )

    assert asyncio.run(adapter.embed_texts([])) == []
    assert len(captured_requests) == 0

    vectors = asyncio.run(adapter.embed_texts(["first", "second"]))
    assert len(captured_requests) == 1
    req = captured_requests[0]
    assert str(req.url) == "https://openrouter.ai/api/v1/embeddings"
    assert req.headers["Authorization"] == "Bearer sk-embed-test"
    body = json.loads(req.content.decode("utf-8"))
    assert body == {
        "model": "openai/text-embedding-3-small",
        "input": ["first", "second"],
        "dimensions": 3,
    }
    assert vectors == [[0.1, 0.2, 0.3], [0.4, 0.5, 0.6]]


def test_embedding_adapter_retries_transient_errors_and_fails_on_401() -> None:
    attempts = 0
    sleep_calls: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleep_calls.append(delay)

    def handler(request: httpx2.Request) -> httpx2.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx2.Response(503, json={"error": "temporary"})
        return httpx2.Response(
            200,
            json={
                "model": "openai/text-embedding-3-small",
                "data": [{"object": "embedding", "index": 0, "embedding": [1.0, 2.0]}],
            },
        )

    adapter = OpenAICompatibleEmbeddingAdapter(
        base_url="https://openrouter.ai/api/v1",
        api_key=SecretStr("sk-test"),
        max_retries=1,
        backoff_base_seconds=0.25,
        transport=httpx2.MockTransport(handler),
        sleep_fn=fake_sleep,
    )
    vectors = asyncio.run(adapter.embed_texts(["hello"]))
    assert vectors == [[1.0, 2.0]]
    assert attempts == 2
    assert sleep_calls == [0.25]

    auth_fail_adapter = OpenAICompatibleEmbeddingAdapter(
        base_url="https://openrouter.ai/api/v1",
        api_key=SecretStr("sk-bad"),
        max_retries=2,
        transport=httpx2.MockTransport(lambda _r: httpx2.Response(401, json={"error": "bad key"})),
        sleep_fn=fake_sleep,
    )
    with pytest.raises(LLMNonRetryableError):
        asyncio.run(auth_fail_adapter.embed_texts(["hello"]))


@pytest.mark.parametrize(
    ("payload", "texts", "expected_dim"),
    [
        ({"data": []}, ["a", "b"], None),
        ({"data": [{"index": 0, "embedding": []}]}, ["a"], None),
        ({"data": [{"index": 0, "embedding": [0.1, 0.2]}, {"index": 1, "embedding": [0.3]}]}, ["a", "b"], None),
        ({"data": [{"index": 0, "embedding": [0.1, 0.2]}]}, ["a"], 3),
    ],
)
def test_embedding_adapter_rejects_count_or_dimension_mismatch(
    payload: dict[str, object],
    texts: list[str],
    expected_dim: int | None,
) -> None:
    adapter = OpenAICompatibleEmbeddingAdapter(
        base_url="https://openrouter.ai/api/v1",
        api_key=SecretStr("sk-test"),
        dimensions=expected_dim,
        transport=httpx2.MockTransport(lambda _r: httpx2.Response(200, json=payload)),
    )
    with pytest.raises(LLMEmptyResponseError):
        asyncio.run(adapter.embed_texts(texts))
