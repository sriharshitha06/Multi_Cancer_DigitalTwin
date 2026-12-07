"""Cancer knowledge base educational sections and ingestion status service."""

from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.entities import KnowledgeDocument
from app.rag.kb_ingestor import ingest_cancer_knowledge_base, load_kb_vectorstore, search_general_knowledge

CANCER_TYPES = ["Breast", "Lung", "Oral", "Cervical", "Colon"]

EDUCATIONAL_TOPICS = [
    "Cancer overview",
    "Anatomy and affected organ",
    "Risk factors",
    "Symptoms",
    "Screening",
    "Diagnostic methods",
    "Histopathology",
    "Cancer staging",
    "Biomarkers",
    "Treatment categories",
    "Follow-up and monitoring",
    "Survival analysis concepts",
    "Recurrence concepts",
]

TOPIC_QUERY_MAP: Dict[str, str] = {
    "Breast": "breast cancer screening mammography ER PR HER2 staging treatment",
    "Lung": "lung cancer tobacco smoking non-small cell pulmonary screening",
    "Oral": "oral cancer mouth visual examination tobacco early detection",
    "Cervical": "cervical cancer HPV screening cytology VIA precancerous lesions",
    "Colon": "colorectal colon cancer screening colonoscopy fecal occult blood",
}


def get_knowledge_status(db: Session) -> Dict[str, Any]:
    """Return ingestion status for Cancer_KB.pdf."""
    settings = get_settings()
    doc = db.query(KnowledgeDocument).order_by(KnowledgeDocument.doc_id.desc()).first()
    vs_ready = load_kb_vectorstore() is not None
    return {
        "pdf_exists": settings.knowledge_base_pdf.exists(),
        "pdf_path": settings.knowledge_base_pdf.relative_to(settings.project_root).as_posix(),
        "vector_store_ready": vs_ready,
        "supported_cancers": CANCER_TYPES,
        "educational_topics": EDUCATIONAL_TOPICS,
        "document_record": (
            {
                "doc_id": doc.doc_id,
                "title": doc.title,
                "total_pages": doc.total_pages,
                "total_chunks": doc.total_chunks,
                "embedding_model": doc.embedding_model,
                "ingestion_status": doc.ingestion_status,
                "ingested_at": doc.ingested_at.isoformat() if doc.ingested_at else None,
            }
            if doc
            else None
        ),
    }


def get_cancer_educational_sections(db: Session, cancer_type: str) -> Dict[str, Any]:
    """Retrieve grounded Cancer_KB.pdf educational passages organized by oncology section."""
    matched = next((c for c in CANCER_TYPES if c.lower() == cancer_type.strip().lower()), None)
    if matched is None:
        return {"cancer_type": cancer_type, "sections": [], "note": "Unsupported cancer category."}

    if load_kb_vectorstore() is None:
        try:
            ingest_cancer_knowledge_base(db, force_rebuild=False)
        except Exception:
            pass

    sections: List[Dict[str, Any]] = []
    for topic in EDUCATIONAL_TOPICS:
        q = f"{matched} cancer {topic} {TOPIC_QUERY_MAP.get(matched, '')}"
        hits = search_general_knowledge(q, k=2)
        sections.append(
            {
                "topic": topic,
                "passages": [
                    {
                        "page": h.get("page"),
                        "source": h.get("source"),
                        "excerpt": h["content"][:500],
                    }
                    for h in hits
                ],
            }
        )

    return {
        "cancer_type": matched,
        "source_document": "Data/Knowledge_base/Cancer_KB.pdf",
        "educational_disclaimer": "General cancer educational evidence retrieved from Cancer_KB.pdf; separate from individual patient clinical records.",
        "sections": sections,
    }
