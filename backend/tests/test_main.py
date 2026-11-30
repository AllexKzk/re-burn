from fastapi.testclient import TestClient

from app.main import create_app


def test_root_returns_hello_world() -> None:
    response = TestClient(create_app()).get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Hello, world!"}
