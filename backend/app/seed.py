"""Idempotent demo seed and database reset.

Demo users all share the password from DEMO_PASSWORD (env). They exist only for local or demo use.
"""

from __future__ import annotations

import logging
from pathlib import Path

from alembic.config import Config
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from alembic import command
from app.core.config import get_settings
from app.core.security import hash_password
from app.db.models import ROLE_NAMES, Project, QaRule, QaRuleSet, Role, User
from app.db.session import get_engine, get_sessionmaker
from app.qa.defaults import DEFAULT_RULES, RULE_SET_CONFIG

logger = logging.getLogger(__name__)
BACKEND_DIR = Path(__file__).resolve().parents[1]

DEMO_USERS = [
    ("admin@demo.local", "Demo Admin", "admin"),
    ("reviewer@demo.local", "Demo Reviewer", "reviewer"),
    ("annotator@demo.local", "Demo Annotator", "annotator"),
    ("viewer@demo.local", "Demo Viewer", "viewer"),
]
DEFAULT_RULE_SET_NAME = "default"
DEMO_PROJECT = "Synthetic Urban Demo"


def alembic_config(database_url: str | None = None) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    if database_url:
        cfg.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    return cfg


def seed_roles_and_users(db: Session, demo_password: str) -> None:
    roles = {r.name: r for r in db.scalars(select(Role))}
    for name in ROLE_NAMES:
        if name not in roles:
            roles[name] = Role(name=name)
            db.add(roles[name])
    db.flush()
    existing = set(db.scalars(select(User.email)))
    for email, full_name, role in DEMO_USERS:
        if email not in existing:
            db.add(
                User(
                    email=email,
                    full_name=full_name,
                    role_id=roles[role].id,
                    password_hash=hash_password(demo_password),
                )
            )


def seed_default_rule_set(db: Session) -> QaRuleSet:
    rule_set = db.scalar(
        select(QaRuleSet).where(QaRuleSet.name == DEFAULT_RULE_SET_NAME, QaRuleSet.version_no == 1)
    )
    if rule_set is None:
        rule_set = QaRuleSet(name=DEFAULT_RULE_SET_NAME, version_no=1, config=RULE_SET_CONFIG)
        db.add(rule_set)
        db.flush()
        for rule_id, (severity, params) in DEFAULT_RULES.items():
            db.add(
                QaRule(
                    rule_set_id=rule_set.id,
                    rule_id=rule_id,
                    severity=severity,
                    params=params,
                    enabled=True,
                )
            )
    return rule_set


def seed_demo_project(db: Session) -> Project:
    project = db.scalar(select(Project).where(Project.name == DEMO_PROJECT))
    if project is None:
        project = Project(
            name=DEMO_PROJECT, description="Synthetic scenes only. No real sensor or client data."
        )
        db.add(project)
        db.flush()
    return project


def seed_all(demo_password: str | None = None) -> None:
    configured = get_settings().demo_password
    password = demo_password or (configured.get_secret_value() if configured else None)
    if not password:
        raise SystemExit("DEMO_PASSWORD is not set (see .env.example)")
    with get_sessionmaker()() as db:
        seed_roles_and_users(db, password)
        seed_default_rule_set(db)
        project = seed_demo_project(db)
        db.commit()
        seeded = seed_demo_dataset(db, project)
    logger.info("seed complete")
    print(
        "seed complete: roles, demo users, default rule set v1, demo project"
        + (", synthetic dataset + QA run" if seeded else "")
    )


def seed_demo_dataset(db: Session, project: Project) -> bool:
    """Import the synthetic scene and run QA once, so the demo opens with data."""
    from app import synthetic
    from app.db.models import Dataset
    from app.services import imports, qa_runs

    if db.scalar(select(Dataset).where(Dataset.project_id == project.id)) is not None:
        return False
    admin = db.scalar(select(User).where(User.email == DEMO_USERS[0][0]))
    rule_set = seed_default_rule_set(db)
    assert admin is not None
    data = synthetic.scene_to_json(synthetic.generate_scene()).encode()
    run = imports.import_file(
        db,
        get_settings(),
        admin,
        project.id,
        "synthetic-urban-001",
        "synthetic-urban-001.json",
        data,
        is_synthetic=True,
    )
    assert run.dataset_version_id is not None
    qa_runs.execute(db, admin, run.dataset_version_id, rule_set.id)
    return True


def reset_database() -> None:
    """Drop everything in the public schema, re-run migrations, re-seed."""
    with get_engine().begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    command.upgrade(alembic_config(), "head")
    seed_all()
