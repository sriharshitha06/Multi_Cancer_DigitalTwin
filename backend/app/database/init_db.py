"""Initial database schema for Multi-Cancer Explainable Digital Twin Framework."""

from app.database.base import Base
from app.database.session import engine
import app.models  # noqa: F401


def init_db() -> None:
    """Create all database tables idempotently."""
    Base.metadata.create_all(bind=engine)
