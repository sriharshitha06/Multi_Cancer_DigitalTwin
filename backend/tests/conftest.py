"""Shared pytest fixtures for isolated backend unit tests."""

import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.database.base import Base  # noqa: E402
import app.models  # noqa: E402, F401


@pytest.fixture()
def isolated_env(tmp_path: Path):
    """Redirect uploads, models, and vector store to a temporary test directory."""
    settings = get_settings()
    orig_upload = settings.UPLOAD_DIR
    orig_models = settings.MODELS_DIR
    orig_vs = settings.VECTOR_STORE_DIR

    settings.UPLOAD_DIR = str(tmp_path / "uploads")
    settings.MODELS_DIR = str(tmp_path / "models")
    settings.VECTOR_STORE_DIR = str(tmp_path / "vector_store")
    try:
        yield tmp_path
    finally:
        settings.UPLOAD_DIR = orig_upload
        settings.MODELS_DIR = orig_models
        settings.VECTOR_STORE_DIR = orig_vs


@pytest.fixture()
def db_session(isolated_env: Path):
    """Provide a fresh per-test SQLite session with foreign keys enabled."""
    db_file = isolated_env / "unit_test.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()
