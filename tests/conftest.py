"""Integration test fixtures using FastAPI TestClient against an isolated test DB."""

import sys
from pathlib import Path

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.database.base import Base  # noqa: E402
from app.database.session import get_db  # noqa: E402
import app.models  # noqa: E402, F401
from app.main import app  # noqa: E402


@pytest.fixture()
def api_client(tmp_path: Path):
    """Provide a FastAPI TestClient wired to an isolated SQLite DB and temp artifact dirs."""
    settings = get_settings()
    orig_upload = settings.UPLOAD_DIR
    orig_models = settings.MODELS_DIR
    orig_vs = settings.VECTOR_STORE_DIR

    settings.UPLOAD_DIR = str(tmp_path / "uploads")
    settings.MODELS_DIR = str(tmp_path / "models")
    settings.VECTOR_STORE_DIR = str(tmp_path / "vector_store")

    db_file = tmp_path / "integration_test.db"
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

    def _override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    client = TestClient(app)
    try:
        yield client
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
        settings.UPLOAD_DIR = orig_upload
        settings.MODELS_DIR = orig_models
        settings.VECTOR_STORE_DIR = orig_vs
