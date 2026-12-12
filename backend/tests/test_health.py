from collections.abc import Iterator

from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.main import app


def test_health_ok() -> None:
    r = TestClient(app).get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_ready_ok_with_database(migrated_engine: Engine) -> None:
    def _db() -> Iterator[Session]:
        with Session(migrated_engine) as s:
            yield s

    app.dependency_overrides[get_db] = _db
    try:
        r = TestClient(app).get("/ready")
    finally:
        app.dependency_overrides.clear()
    assert r.status_code == 200
    assert r.json() == {"status": "ready"}


def test_ready_503_when_database_down() -> None:
    class Broken:
        def execute(self, *_: object) -> None:
            raise RuntimeError("db down")

    def _db() -> Iterator[Broken]:
        yield Broken()

    app.dependency_overrides[get_db] = _db
    try:
        r = TestClient(app).get("/ready")
    finally:
        app.dependency_overrides.clear()
    assert r.status_code == 503
    assert r.json() == {"status": "unavailable"}
    assert "db down" not in r.text  # no internal details leaked


def test_openapi_available() -> None:
    assert TestClient(app).get("/openapi.json").status_code == 200
