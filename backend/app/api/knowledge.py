"""Cancer Knowledge Base (Cancer_KB.pdf) ingestion and retrieval endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.rag.kb_ingestor import ingest_cancer_knowledge_base, search_general_knowledge
from app.services.knowledge_service import get_cancer_educational_sections, get_knowledge_status

router = APIRouter(prefix="/api/knowledge", tags=["Cancer Knowledge Base"])


@router.post("/ingest")
def ingest_knowledge_endpoint(force_rebuild: bool = False, db: Session = Depends(get_db)):
    try:
        return ingest_cancer_knowledge_base(db, force_rebuild=force_rebuild)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Knowledge base ingestion failed: {exc}") from exc


@router.get("/status")
def knowledge_status_endpoint(db: Session = Depends(get_db)):
    return get_knowledge_status(db)


@router.get("/sections/{cancer_type}")
def cancer_sections_endpoint(cancer_type: str, db: Session = Depends(get_db)):
    return get_cancer_educational_sections(db, cancer_type)


@router.get("/search")
def search_knowledge_endpoint(
    q: str = Query(..., min_length=2),
    cancer_type: str | None = Query(default=None),
    k: int = Query(default=5, ge=1, le=12),
):
    hits = search_general_knowledge(query=q, k=k, cancer_filter=cancer_type)
    return {"query": q, "results": hits}
