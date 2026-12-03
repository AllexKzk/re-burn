import os
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from hypothesis import given, settings
from hypothesis import strategies as st

from app.main import create_app


def test_fresh_grid_is_created_once_and_survives_restart(tmp_path: Path) -> None:
    database_url = f"sqlite:///{tmp_path / 'cemetery.db'}"
    first = TestClient(create_app(database_url)).get("/cemetery")
    second = TestClient(create_app(database_url)).get("/cemetery")

    assert first.status_code == second.status_code == 200
    plots = first.json()["plots"]
    assert len(plots) == 25
    assert {(plot["x"], plot["y"]) for plot in plots} == {
        (x, y) for x in range(5) for y in range(5)
    }
    assert all(plot["price"] == 1 for plot in plots)
    assert second.json() == first.json()



def test_existing_larger_grid_preserves_hidden_plots_without_their_influence(tmp_path: Path) -> None:
    path = tmp_path / "cemetery.db"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE cemeteries (id INTEGER PRIMARY KEY)")
        db.execute("CREATE TABLE plots (cemetery_id INTEGER, x INTEGER, y INTEGER, "
                   "price FLOAT NOT NULL, entered_price FLOAT NOT NULL DEFAULT 1, "
                   "PRIMARY KEY (cemetery_id, x, y))")
        db.execute("INSERT INTO cemeteries VALUES (1)")
        db.executemany("INSERT INTO plots VALUES (1, ?, ?, ?, ?)", [
            (0, 0, 11.0, 1.0), (5, 0, 11.0, 11.0)
        ])
    client = TestClient(create_app(f"sqlite:///{path}"))

    response = client.get("/cemetery")

    assert response.status_code == 200
    assert len(response.json()["plots"]) == 25
    assert all(cell["price"] == 1 for cell in response.json()["plots"])
    assert len(client.post("/cemetery/plots", json={"x": 0, "y": 0, "price": 2}).json()["plots"]) == 25
    with sqlite3.connect(path) as db:
        db.execute("CREATE TRIGGER reject_plot_updates BEFORE UPDATE ON plots "
                   "BEGIN SELECT RAISE(ABORT, 'unexpected write'); END")
    assert client.get("/cemetery").status_code == 200
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT entered_price FROM plots WHERE x = 5 AND y = 0").fetchone() == (11.0,)

def test_storage_failure_returns_service_unavailable(tmp_path: Path) -> None:
    database_url = f"sqlite:///{tmp_path / 'missing' / 'cemetery.db'}"

    response = TestClient(create_app(database_url)).get("/cemetery")

    assert response.status_code == 503
    assert response.json() == {"detail": "Cemetery storage is unavailable"}


@pytest.mark.skipif(
    not os.getenv("REBURN_TEST_POSTGRES_URL"), reason="requires an empty local PostgreSQL database"
)
def test_concurrent_first_requests_initialize_postgres_once() -> None:
    database_url = os.environ["REBURN_TEST_POSTGRES_URL"]
    app = create_app(database_url)
    barrier = Barrier(8)

    def fetch() -> tuple[int, int]:
        barrier.wait()
        response = TestClient(app).get("/cemetery")
        return response.status_code, len(response.json().get("plots", []))

    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(lambda _: fetch(), range(8)))

    assert results == [(200, 25)] * 8


def test_edit_recalculates_grid_and_survives_restart(tmp_path: Path) -> None:
    database_url = f"sqlite:///{tmp_path / 'cemetery.db'}"
    client = TestClient(create_app(database_url))

    response = client.post('/cemetery/plots', json={'x': 0, 'y': 0, 'price': 10})

    assert response.status_code == 200
    plots = response.json()['plots']
    assert len(plots) == 25
    assert plots[0]['price'] == pytest.approx(10)
    assert plots[1]['price'] == pytest.approx(4.3109149705)
    assert TestClient(create_app(database_url)).get('/cemetery').json() == response.json()


def test_edit_adds_and_replaces_contributions(tmp_path: Path) -> None:
    client = TestClient(create_app(f"sqlite:///{tmp_path / 'cemetery.db'}"))
    client.post("/cemetery/plots", json={"x": 0, "y": 0, "price": 10})
    response = client.post("/cemetery/plots", json={"x": 1, "y": 0, "price": 3})
    assert response.json()["plots"][0]["price"] == pytest.approx(10.7357588823)
    assert response.json()["plots"][1]["price"] == pytest.approx(6.3109149705)

    response = client.post("/cemetery/plots", json={"x": 0, "y": 0, "price": 5})
    assert response.json()["plots"][0]["price"] == pytest.approx(5.7357588823)
    assert response.json()["plots"][1]["price"] == pytest.approx(4.4715177647)
    response = client.post("/cemetery/plots", json={"x": 1, "y": 0, "price": 1})
    assert response.json()["plots"][0]["price"] == pytest.approx(5)


@pytest.mark.parametrize("payload", [
    {"x": -1, "y": 0, "price": 10},
    {"x": 0, "y": 5, "price": 10},
    {"x": 0.5, "y": 0, "price": 10},
    {"x": 0, "y": 0, "price": 0.99},
    {"x": 0, "y": 0, "price": "10"},
])
def test_invalid_edit_preserves_grid(tmp_path: Path, payload: dict[str, object]) -> None:
    client = TestClient(create_app(f"sqlite:///{tmp_path / 'cemetery.db'}"))
    original = client.get("/cemetery").json()
    assert client.post("/cemetery/plots", json=payload).status_code == 422
    assert client.get("/cemetery").json() == original


def test_failed_calculation_rolls_back_all_changes(tmp_path: Path) -> None:
    client = TestClient(create_app(f"sqlite:///{tmp_path / 'cemetery.db'}"))
    client.post("/cemetery/plots", json={"x": 0, "y": 0, "price": 1.7e308})
    original = client.get("/cemetery").json()
    assert client.post("/cemetery/plots", json={"x": 1, "y": 0, "price": 1.7e308}).status_code == 422
    assert client.get("/cemetery").json() == original
    # The failed anchor must not influence subsequent successful recalculations either.
    response = client.post("/cemetery/plots", json={"x": 0, "y": 0, "price": 1})
    assert all(cell["price"] == 1 for cell in response.json()["plots"])


def test_update_storage_failure_returns_service_unavailable(tmp_path: Path) -> None:
    client = TestClient(create_app(f"sqlite:///{tmp_path / 'missing' / 'cemetery.db'}"))
    response = client.post("/cemetery/plots", json={"x": 0, "y": 0, "price": 10})
    assert response.status_code == 503


@pytest.mark.skipif(
    not os.getenv("REBURN_TEST_POSTGRES_URL"), reason="requires a local PostgreSQL database"
)
def test_postgres_concurrent_edits_preserve_both_anchors() -> None:
    app = create_app(os.environ["REBURN_TEST_POSTGRES_URL"])
    client = TestClient(app)
    # Independent coordinates are reset through the public API before the concurrent edits.
    for x in (3, 4):
        assert client.post("/cemetery/plots", json={"x": x, "y": 4, "price": 1}).status_code == 200
    barrier = Barrier(2)

    def edit(x: int) -> int:
        barrier.wait()
        return TestClient(app).post(
            "/cemetery/plots", json={"x": x, "y": 4, "price": 10}
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        assert list(executor.map(edit, (3, 4))) == [200, 200]
    plots = client.get("/cemetery").json()["plots"]
    assert plots[23]["price"] == pytest.approx(13.3109149705)
    assert plots[24]["price"] == pytest.approx(13.3109149705)


def test_nonfinite_price_is_rejected(tmp_path: Path) -> None:
    client = TestClient(create_app(f"sqlite:///{tmp_path / 'cemetery.db'}"))
    response = client.post(
        "/cemetery/plots", content='{"x":0,"y":0,"price":1e309}',
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 422


_dirty_values = st.one_of(
    st.text(),
    st.none(),
    st.booleans(),
    st.lists(st.integers(), max_size=3),
    st.dictionaries(st.text(max_size=5), st.integers(), max_size=2),
)


@pytest.fixture(scope="module")
def dirty_client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    db_path = tmp_path_factory.mktemp("dirty") / "cemetery.db"
    return TestClient(create_app(f"sqlite:///{db_path}"))


@settings(max_examples=200)
@given(
    payload=st.one_of(
        st.fixed_dictionaries({"x": _dirty_values, "y": st.just(0), "price": st.just(10)}),
        st.fixed_dictionaries({"x": st.just(0), "y": _dirty_values, "price": st.just(10)}),
        st.fixed_dictionaries({"x": st.just(0), "y": st.just(0), "price": _dirty_values}),
    )
)
def test_property_dirty_field_values_are_rejected(
    dirty_client: TestClient, payload: dict[str, object]
) -> None:
    original = dirty_client.get("/cemetery").json()
    response = dirty_client.post("/cemetery/plots", json=payload)

    assert response.status_code == 422
    assert dirty_client.get("/cemetery").json() == original


@settings(max_examples=200)
@given(
    raw_body=st.one_of(
        st.just(""),
        st.text().filter(lambda s: not s.lstrip().startswith("{")),
        st.text().map(lambda s: "{" + s),
        st.binary().filter(lambda b: not b.lstrip().startswith(b"{")),
    )
)
def test_property_dirty_raw_bodies_are_rejected(
    dirty_client: TestClient, raw_body: str | bytes
) -> None:
    response = dirty_client.post(
        "/cemetery/plots",
        content=raw_body,
        headers={"content-type": "application/json"},
    )

    assert response.status_code in (400, 422)
