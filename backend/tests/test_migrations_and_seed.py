from sqlalchemy import Engine, create_engine, func, inspect, select, text
from sqlalchemy.orm import Session

from alembic import command
from app.db.models import QaRule, QaRuleSet, Role, User
from app.qa.defaults import DEFAULT_RULES
from app.seed import alembic_config, seed_default_rule_set, seed_demo_project, seed_roles_and_users

EXPECTED_TABLES = {
    "users",
    "roles",
    "projects",
    "datasets",
    "dataset_versions",
    "import_runs",
    "frames",
    "annotations",
    "tracks",
    "qa_rule_sets",
    "qa_rules",
    "qa_runs",
    "qa_findings",
    "reviews",
    "comments",
    "audit_events",
    "ai_suggestions",
}


def test_upgrade_creates_all_tables(migrated_engine: Engine) -> None:
    assert set(inspect(migrated_engine).get_table_names()) >= EXPECTED_TABLES


def test_key_indexes_exist(migrated_engine: Engine) -> None:
    insp = inspect(migrated_engine)
    ann = {tuple(ix["column_names"]) for ix in insp.get_indexes("annotations")}
    assert {("frame_id",), ("track_id",), ("class_name",)} <= ann
    findings = {tuple(ix["column_names"]) for ix in insp.get_indexes("qa_findings")}
    assert ("qa_run_id", "status") in findings


def test_downgrade_then_upgrade_round_trip(db_url: str, migrated_engine: Engine) -> None:
    cfg = alembic_config(db_url)
    cfg.attributes["configure_logger"] = False
    command.downgrade(cfg, "base")
    assert not (EXPECTED_TABLES & set(inspect(create_engine(db_url)).get_table_names()))
    command.upgrade(cfg, "head")
    assert set(inspect(migrated_engine).get_table_names()) >= EXPECTED_TABLES


def test_seed_is_idempotent(migrated_engine: Engine) -> None:
    with Session(migrated_engine) as db:
        for _ in range(2):
            seed_roles_and_users(db, "pw-for-tests")
            seed_default_rule_set(db)
            seed_demo_project(db)
            db.commit()
        assert db.scalar(select(func.count()).select_from(Role)) == 4
        assert db.scalar(select(func.count()).select_from(User)) == 4
        assert db.scalar(select(func.count()).select_from(QaRuleSet)) == 1
        assert db.scalar(select(func.count()).select_from(QaRule)) == len(DEFAULT_RULES) == 13
        hashes = db.scalars(select(User.password_hash)).all()
        assert all(h.startswith("$argon2") for h in hashes)  # never plaintext


def test_invalid_severity_rejected_by_db(migrated_engine: Engine) -> None:
    with migrated_engine.connect() as conn:
        rs_id = conn.execute(text("SELECT id FROM qa_rule_sets LIMIT 1")).scalar()
        try:
            conn.execute(
                text(
                    "INSERT INTO qa_rules (rule_set_id, rule_id, enabled, severity, params) "
                    "VALUES (:r, 'QA-999', true, 'bogus', '{}')"
                ),
                {"r": rs_id},
            )
        except Exception as exc:  # noqa: BLE001
            assert "severity" in str(exc)
        else:
            raise AssertionError("check constraint did not fire")
