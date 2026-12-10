"""Database engine, session factory, and initialization helpers for ClauseGuard HITL."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "clauseguard.db"


def get_database_url() -> str:
    """Return the SQLAlchemy database URL from environment or default SQLite file."""
    return os.environ.get("CLAUSEGUARD_DB_URL", f"sqlite:///{DEFAULT_DB_PATH.as_posix()}")


def _make_engine():
    db_url = get_database_url()
    connect_args = {"check_same_thread": False} if db_url.startswith("sqlite") else {}
    return create_engine(db_url, connect_args=connect_args, future=True)


engine = _make_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all tables and populate initial historical seed data if empty."""
    from backend import models  # noqa: F401
    from backend.seed_data import seed_default_playbook_rules, seed_initial_evaluation_data

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_default_playbook_rules(db)
        seed_initial_evaluation_data(db)
    finally:
        db.close()
