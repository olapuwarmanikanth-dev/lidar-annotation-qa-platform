"""API test fixtures: clean DB per test, seeded users per role, isolated upload dir."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker

from app import synthetic
from app.core.config import get_settings
from app.core.ratelimit import limiter
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.seed import seed_default_rule_set, seed_demo_project, seed_roles_and_users

PASSWORD = "test-password-123"
SAMPLE_JSON = synthetic.scene_to_json(synthetic.generate_scene()).encode()
SAMPLE_CSV = synthetic.scene_to_csv(synthetic.generate_scene()).encode()


class Api:
    def __init__(self, client: TestClient, ids: dict[str, int]) -> None:
        self.client = client
        self.ids = ids
        self._tokens: dict[str, str] = {}

    def token(self, role: str) -> str:
        if role not in self._tokens:
            r = self.client.post(
                "/api/v1/auth/login", json={"email": f"{role}@demo.local", "password": PASSWORD}
            )
            assert r.status_code == 200, r.text
            self._tokens[role] = r.json()["access_token"]
            limiter.reset()
        return self._tokens[role]

    def h(self, role: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token(role)}"}

    def import_sample(
        self,
        role: str = "admin",
        fmt: str = "json",
        name: str = "synthetic-urban-001",
        data: bytes | None = None,
        filename: str | None = None,
    ) -> Any:
        payload = data if data is not None else (SAMPLE_JSON if fmt == "json" else SAMPLE_CSV)
        return self.client.post(
            "/api/v1/datasets/import",
            headers=self.h(role),
            data={"project_id": str(self.ids["project"]), "dataset_name": name},
            files={"file": (filename or f"sample.{fmt}", payload, "application/octet-stream")},
        )

    def run_qa(self, role: str = "admin") -> dict[str, Any]:
        imp = self.import_sample()
        assert imp.status_code == 201, imp.text
        r = self.client.post(
            "/api/v1/qa-runs",
            headers=self.h(role),
            json={
                "dataset_version_id": imp.json()["dataset_version_id"],
                "rule_set_id": self.ids["rule_set"],
            },
        )
        assert r.status_code == 201, r.text
        limiter.reset()
        out: dict[str, Any] = r.json()
        return out


@pytest.fixture
def api(migrated_engine: Engine, tmp_path: Path) -> Iterator[Api]:
    tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
    with migrated_engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    with Session(migrated_engine) as db:
        seed_roles_and_users(db, PASSWORD)
        rs = seed_default_rule_set(db)
        project = seed_demo_project(db)
        db.commit()
        ids = {"rule_set": rs.id, "project": project.id}

    maker = sessionmaker(bind=migrated_engine, expire_on_commit=False)

    def _db() -> Iterator[Session]:
        with maker() as s:
            yield s

    settings = get_settings()
    old_dir = settings.data_dir
    settings.data_dir = tmp_path
    app.dependency_overrides[get_db] = _db
    limiter.reset()
    try:
        yield Api(TestClient(app), ids)
    finally:
        app.dependency_overrides.clear()
        settings.data_dir = old_dir
        limiter.reset()
