"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
import secrets
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Centralized configuration for the backend application."""

    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(PROJECT_ROOT / "backend" / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Multi-Cancer Explainable Digital Twin Framework"
    APP_ENV: str = "development"
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"

    # AUTH_SECRET_KEY should be set to a stable, high-entropy value in deployments.
    # The generated default supports local development without a predictable key.
    AUTH_SECRET_KEY: str = Field(default_factory=lambda: secrets.token_urlsafe(48))
    ADMIN_USERNAME: str = "hospital-admin"
    # Synthetic local-demo default only. Auth endpoints reject it outside development.
    ADMIN_PASSWORD: str = "admin"

    DATABASE_URL: str = f"sqlite:///{(PROJECT_ROOT / 'backend' / 'multi_cancer_dt.db').as_posix()}"

    DATA_DIR: str = "Data"
    UPLOAD_DIR: str = "backend/uploads"
    MODELS_DIR: str = "models"
    VECTOR_STORE_DIR: str = "models/vector_store"

    MAX_UPLOAD_SIZE_MB: int = 20

    BIOBERT_MODEL: str = "dmis-lab/biobert-base-cased-v1.2"
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    OCR_LANGUAGES: str = "en"

    LLM_PROVIDER: str = "none"
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.1"

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def project_root(self) -> Path:
        return PROJECT_ROOT

    @property
    def data_path(self) -> Path:
        return (PROJECT_ROOT / self.DATA_DIR).resolve()

    @property
    def knowledge_base_pdf(self) -> Path:
        return (self.data_path / "Knowledge_base" / "Cancer_KB.pdf").resolve()

    @property
    def dataset_path(self) -> Path:
        return (self.data_path / "patient_dataset").resolve()

    @property
    def upload_path(self) -> Path:
        path = (PROJECT_ROOT / self.UPLOAD_DIR).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def models_path(self) -> Path:
        path = (PROJECT_ROOT / self.MODELS_DIR).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def vector_store_path(self) -> Path:
        path = (PROJECT_ROOT / self.VECTOR_STORE_DIR).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
