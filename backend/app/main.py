"""Main FastAPI application entry point."""

from contextlib import asynccontextmanager
import logging

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    auth,
    cancer_management,
    chatbot,
    dashboard,
    digital_twin,
    knowledge,
    monitoring,
    patients,
    predictions,
    reports,
)
from app.core.auth import authorize_request, provision_development_patient_accounts
from app.core.config import get_settings
from app.core.logging_config import setup_logging
from app.database.init_db import init_db
from app.database.session import SessionLocal
from app.services.data_importer import run_initial_dataset_import

setup_logging()
logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize database schema and idempotently import the synthetic dataset on startup."""
    init_db()
    db = SessionLocal()
    try:
        summary = run_initial_dataset_import(db)
        logger.info("Startup dataset verification completed: %s", summary)
    except Exception as exc:
        logger.exception("Startup dataset import encountered an error: %s", exc)
    finally:
        try:
            created_accounts = provision_development_patient_accounts(db)
            if created_accounts:
                logger.info("Created %s development patient login accounts.", created_accounts)
        except Exception as exc:
            logger.exception("Development patient account provisioning encountered an error: %s", exc)
        db.close()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description=(
        "Research-oriented multi-cancer explainable Digital Twin platform integrating "
        "patient records, EasyOCR + BioBERT report processing, dual-source LangChain RAG, "
        "simulated wearable anomaly detection, DeepSurv, XGBoost, and SHAP."
    ),
    lifespan=lifespan,
    dependencies=[Depends(authorize_request)],
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(patients.router)
app.include_router(reports.router)
app.include_router(digital_twin.router)
app.include_router(cancer_management.router)
app.include_router(predictions.router)
app.include_router(monitoring.router)
app.include_router(chatbot.router)
app.include_router(knowledge.router)


@app.get("/api/health", tags=["Health"])
def health_check():
    return {"status": "ok", "app": settings.APP_NAME}
