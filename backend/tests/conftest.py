"""Shared fixtures.

DB tests run against TEST_DATABASE_URL, which is wiped. Never point it at real data.
"""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest
from sqlalchemy import Engine, create_engine, text

from alembic import command
from app.core.config import get_settings


def _test_db_url() -> str | None:
    return os.environ.get("TEST_DATABASE_URL") or get_settings().test_database_url


@pytest.fixture(scope="session")
def db_url() -> str:
    url = _test_db_url()
    if not url:
        pytest.skip("TEST_DATABASE_URL not configured")
    assert "test" in url.rsplit("/", 1)[-1], "refusing to run against a non-test database"
    return url


def _wipe(engine: Engine) -> None:
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))


@pytest.fixture(scope="session")
def migrated_engine(db_url: str) -> Iterator[Engine]:
    from app.seed import alembic_config

    engine = create_engine(db_url)
    _wipe(engine)
    cfg = alembic_config(db_url)
    cfg.attributes["configure_logger"] = False
    command.upgrade(cfg, "head")
    yield engine
    engine.dispose()


from api_fixtures import api  # noqa: E402, F401  (re-exported fixture)
