from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.personas.application import PersonaProfile, PersonaReply
from app.personas.domain import RetrievedFact
from app.personas.router import get_persona_chat_port, get_persona_retriever


class _CapturingChatPort:
    def __init__(self) -> None:
        self.last_profile: PersonaProfile | None = None

    async def generate_reply(
        self,
        profile: PersonaProfile,
        facts: list[RetrievedFact],
        user_message: str,
    ) -> PersonaReply:
        self.last_profile = profile
        return PersonaReply(text="Привет!", cited_fact_ids=[], tool_calls_made=[])


class _EmptyRetriever:
    async def append_chat_message(self, *args: object, **kwargs: object) -> None:
        return None


def test_onboarding_injected_into_chat_prompt_profile(tmp_path: Path) -> None:
    db_path = tmp_path / "onboarding_chat.db"
    app = create_app(database_url=f"sqlite:///{db_path}")
    capturing_chat = _CapturingChatPort()
    app.dependency_overrides[get_persona_chat_port] = lambda: capturing_chat
    app.dependency_overrides[get_persona_retriever] = lambda: _EmptyRetriever()

    with TestClient(app) as client:
        save_res = client.post(
            "/personas/plot-0-1/onboarding",
            json={
                "full_name": "Соколова Мария Викторовна",
                "birth_date_city": "22 июня 1988, Казань",
                "completed": True,
            },
        )
        assert save_res.status_code == 200

        stream_res = client.post(
            "/personas/plot-0-1/chat/stream",
            json={"user_message": "Расскажи о себе"},
        )
        assert stream_res.status_code == 200

    assert capturing_chat.last_profile is not None
    joined = " | ".join(capturing_chat.last_profile.boundaries)
    assert "Полное имя (ФИО): Соколова Мария Викторовна" in joined
    assert "Дата и город рождения: 22 июня 1988, Казань" in joined


def test_onboarding_roundtrip_and_validation(tmp_path: Path) -> None:
    db_path = tmp_path / "onboarding.db"
    app = create_app(database_url=f"sqlite:///{db_path}")

    with TestClient(app) as client:
        initial = client.get("/personas/plot-1-2/onboarding")
        assert initial.status_code == 200
        assert initial.json() == {"persona_id": "plot-1-2", "onboarding": None}

        blank_res = client.post(
            "/personas/plot-1-2/onboarding",
            json={"full_name": "   ", "birth_date_city": None, "completed": False},
        )
        assert blank_res.status_code == 422

        saved = client.post(
            "/personas/plot-1-2/onboarding",
            json={
                "full_name": "Иванов Иван Иванович",
                "birth_date_city": None,
                "completed": False,
            },
        )
        assert saved.status_code == 200
        assert saved.json()["onboarding"]["full_name"] == "Иванов Иван Иванович"
        assert saved.json()["onboarding"]["birth_date_city"] is None
        assert saved.json()["onboarding"]["completed"] is False

        updated = client.post(
            "/personas/plot-1-2/onboarding",
            json={
                "full_name": "Иванов Иван Иванович",
                "birth_date_city": "14 мая 1990, Санкт-Петербург",
                "will_text": "Передать библиотеку внукам.",
                "role_usernames": {
                    "family": ["@wife"],
                    "friends": ["@bestie"],
                    "colleagues": ["@boss"],
                },
                "completed": True,
            },
        )
        assert updated.status_code == 200
        assert updated.json()["onboarding"]["birth_date_city"] == "14 мая 1990, Санкт-Петербург"
        assert updated.json()["onboarding"]["has_will"] is True
        assert "will_text" not in updated.json()["onboarding"]
        assert updated.json()["onboarding"]["role_usernames"] == {
            "family": ["@wife"],
            "friends": ["@bestie"],
            "colleagues": ["@boss"],
        }
        assert updated.json()["onboarding"]["completed"] is True

        too_many = client.post(
            "/personas/plot-1-2/onboarding/approvers",
            json={"labels": ["1", "2", "3", "4"]},
        )
        assert too_many.status_code == 422

        approvers_res = client.post(
            "/personas/plot-1-2/onboarding/approvers",
            json={"labels": ["Мария", "Брат"]},
        )
        assert approvers_res.status_code == 200
        links = approvers_res.json()["links"]
        assert len(links) == 2
        assert links[0]["label"] == "Мария"
        assert "/death-confirm/plot-1-2?token=" in links[0]["url"]

        fetched = client.get("/personas/plot-1-2/onboarding")
        assert fetched.status_code == 200
        assert fetched.json()["onboarding"]["full_name"] == "Иванов Иван Иванович"
        assert fetched.json()["onboarding"]["birth_date_city"] == "14 мая 1990, Санкт-Петербург"
        assert fetched.json()["onboarding"]["has_will"] is True
        assert fetched.json()["onboarding"]["death_approver_count"] == 2
        assert fetched.json()["onboarding"]["completed"] is True
