import json
from typing import Any

from fastapi.testclient import TestClient
from pytest import MonkeyPatch

from app.main import create_app
from app.personas.application import PersonaProfile
from app.personas.domain import IndexedFactDocument, VisibilityCircle
from app.personas.router import get_persona_retriever


class _StubRetriever:
    def __init__(self) -> None:
        self.docs: dict[str, IndexedFactDocument] = {}
        self.profile: PersonaProfile | None = None
        self.chat_messages: list[dict[str, Any]] = []

    async def get_indexed_hashes(
        self,
        persona_id: str,
        visibility: VisibilityCircle | None = None,
    ) -> dict[str, str]:
        return {
            doc.fact_id: doc.content_hash
            for doc in self.docs.values()
            if doc.persona_id == persona_id and (visibility is None or doc.visibility == visibility)
        }

    async def index_facts(self, facts: list[IndexedFactDocument]) -> None:
        for doc in facts:
            self.docs[doc.fact_id] = doc

    async def delete_stale_facts(
        self,
        persona_id: str,
        active_fact_ids: list[str],
        visibility: VisibilityCircle | None = None,
    ) -> int:
        return 0

    async def save_profile(
        self,
        persona_id: str,
        profile: PersonaProfile,
        *,
        owner_user_id: int | None = None,
    ) -> None:
        self.profile = profile

    async def get_persona_status(
        self,
        persona_id: str,
    ) -> tuple[PersonaProfile | None, int, list[str]]:
        matching = [d for d in self.docs.values() if d.persona_id == persona_id]
        visibilities = sorted({str(d.visibility) for d in matching})
        return self.profile, len(matching), visibilities

    async def clear_persona(self, persona_id: str) -> int:
        to_delete = [k for k, v in self.docs.items() if v.persona_id == persona_id]
        for k in to_delete:
            del self.docs[k]
        self.profile = None
        return len(to_delete)

    async def get_fact_chunk(self, persona_id: str, fact_id: str) -> dict[str, str] | None:
        doc = self.docs.get(fact_id)
        if doc is None or doc.persona_id != persona_id:
            return None
        return {
            "fact_id": doc.fact_id,
            "content": doc.content,
            "visibility": str(doc.visibility),
        }

    async def list_chat_messages(self, persona_id: str, *, limit: int = 100) -> list[dict[str, Any]]:
        return self.chat_messages

    async def clear_chat_messages(self, persona_id: str) -> int:
        count = len(self.chat_messages)
        self.chat_messages = []
        return count

    async def get_fact_contents(self, persona_id: str, fact_ids: list[str]) -> list[str]:
        return [self.docs[fid].content for fid in fact_ids if fid in self.docs]


def test_get_persona_status_returns_unindexed_and_rejects_bad_id() -> None:
    app = create_app("sqlite+pysqlite:///:memory:")
    stub = _StubRetriever()
    app.dependency_overrides[get_persona_retriever] = lambda: stub

    with TestClient(app) as client:
        bad = client.get("/personas/..%2Fetc")
        assert bad.status_code in (404, 422)

        resp = client.get("/personas/plot-0-0")
        assert resp.status_code == 200
        assert resp.json() == {
            "persona_id": "plot-0-0",
            "indexed": False,
            "chunk_count": 0,
            "visibilities": [],
            "profile": None,
        }


def test_ingest_persona_archive_validates_payload_and_requires_llm_key(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    app = create_app("sqlite+pysqlite:///:memory:")
    stub = _StubRetriever()
    app.dependency_overrides[get_persona_retriever] = lambda: stub

    payload: dict[str, Any] = {
        "messages": [
            {"id": 1, "type": "message", "date_unixtime": "1700000000", "from": "Alex", "text": "Hello"}
        ]
    }
    with TestClient(app) as client:
        resp = client.post(
            "/personas/plot-0-0/archive",
            files={"file": ("result.json", json.dumps(payload).encode(), "application/json")},
            data={"visibility": "public"},
        )
        assert resp.status_code == 503


def test_clear_persona_archive_deletes_chunks_and_profile() -> None:
    app = create_app("sqlite+pysqlite:///:memory:")
    stub = _StubRetriever()
    stub.docs["f1"] = IndexedFactDocument(
        fact_id="f1",
        persona_id="plot-0-0",
        content="Sample fact",
        embedding=(0.1, 0.2, 0.3),
        content_hash="abc",
        visibility="public",
    )
    app.dependency_overrides[get_persona_retriever] = lambda: stub

    with TestClient(app) as client:
        resp = client.delete("/personas/plot-0-0/archive")
        assert resp.status_code == 200
        assert resp.json() == {"persona_id": "plot-0-0", "deleted_chunks": 1}
        assert stub.docs == {}


def test_list_and_clear_persona_chat_messages() -> None:
    app = create_app("sqlite+pysqlite:///:memory:")
    stub = _StubRetriever()
    stub.chat_messages = [
        {
            "id": 1,
            "role": "user",
            "content": "Привет",
            "cited_fact_ids": [],
            "tool_calls_made": [],
            "insufficient_evidence": False,
            "created_at": "2026-12-22T12:00:00Z",
        }
    ]
    app.dependency_overrides[get_persona_retriever] = lambda: stub

    with TestClient(app) as client:
        listed = client.get("/personas/plot-0-0/chat/messages")
        assert listed.status_code == 200
        assert len(listed.json()["messages"]) == 1

        cleared = client.delete("/personas/plot-0-0/chat/messages")
        assert cleared.status_code == 200
        assert cleared.json() == {"persona_id": "plot-0-0", "deleted_messages": 1}


def test_save_chat_judge_label_writes_calibration_sample(
    tmp_path: Any,
    monkeypatch: MonkeyPatch,
) -> None:
    import app.personas.router as router_mod

    out_file = tmp_path / "judge_calibration.local.jsonl"
    monkeypatch.setattr(router_mod, "_resolve_local_calibration_path", lambda: out_file)

    app = create_app("sqlite+pysqlite:///:memory:")
    stub = _StubRetriever()
    stub.docs["f1"] = IndexedFactDocument(
        fact_id="f1",
        persona_id="plot-0-0",
        content="Elena: Люблю скалодром.",
        embedding=(0.1, 0.2, 0.3),
        content_hash="abc",
        visibility="public",
    )
    app.dependency_overrides[get_persona_retriever] = lambda: stub

    with TestClient(app) as client:
        resp = client.post(
            "/personas/plot-0-0/chat/messages/42/judge-label",
            json={
                "query": "Куда ходишь?",
                "answer": "Хожу на футбол",
                "cited_fact_ids": ["f1"],
                "expected_abstain": False,
                "human_verdict": "FAIL",
                "notes": "перепутал скалодром с футболом",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["saved"] is True
        assert data["sample"]["retrieved_context"] == ["Elena: Люблю скалодром."]
        assert data["sample"]["human_verdict"] == "FAIL"
        assert out_file.is_file()


def test_get_persona_chunk_returns_content_and_404_when_missing() -> None:
    app = create_app("sqlite+pysqlite:///:memory:")
    stub = _StubRetriever()
    stub.docs["chunk-abc"] = IndexedFactDocument(
        fact_id="chunk-abc",
        persona_id="plot-0-0",
        content="[2026-01-01] Elena: Люблю скалодром и кофе.",
        embedding=(0.1, 0.2, 0.3),
        content_hash="abc",
        visibility="public",
    )
    app.dependency_overrides[get_persona_retriever] = lambda: stub

    with TestClient(app) as client:
        ok_resp = client.get("/personas/plot-0-0/chunks/chunk-abc")
        assert ok_resp.status_code == 200
        assert ok_resp.json() == {
            "persona_id": "plot-0-0",
            "fact_id": "chunk-abc",
            "content": "[2026-01-01] Elena: Люблю скалодром и кофе.",
            "visibility": "public",
        }

        missing_resp = client.get("/personas/plot-0-0/chunks/nonexistent")
        assert missing_resp.status_code == 404
