"""Ingestion and vector indexing for Data/Knowledge_base/Cancer_KB.pdf."""

from datetime import datetime, timezone
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.entities import KnowledgeDocument

logger = logging.getLogger(__name__)

_EMBEDDINGS_CACHE: Optional[Any] = None
_KB_VECTORSTORE_CACHE: Optional[FAISS] = None


def get_embeddings_model():
    """Load HuggingFace SentenceTransformer embeddings lazily."""
    global _EMBEDDINGS_CACHE
    if _EMBEDDINGS_CACHE is not None:
        return _EMBEDDINGS_CACHE
    settings = get_settings()
    from langchain_community.embeddings import HuggingFaceEmbeddings

    _EMBEDDINGS_CACHE = HuggingFaceEmbeddings(
        model_name=settings.EMBEDDING_MODEL,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True},
    )
    return _EMBEDDINGS_CACHE


def _detect_cancer_topic(text: str) -> str:
    lower = text.lower()
    if "breast" in lower:
        return "Breast"
    if "cervical" in lower or "cervix" in lower or "hpv" in lower:
        return "Cervical"
    if "oral" in lower or "mouth" in lower or "buccal" in lower or "tongue" in lower:
        return "Oral"
    if "colorectal" in lower or "colon" in lower or "rectal" in lower:
        return "Colon"
    if "lung" in lower or "tobacco" in lower or "smoking" in lower or "pulmonary" in lower:
        return "Lung"
    return "General Oncology"


def get_kb_index_dir() -> Path:
    settings = get_settings()
    idx_dir = settings.vector_store_path / "cancer_kb_faiss"
    idx_dir.mkdir(parents=True, exist_ok=True)
    return idx_dir


def ingest_cancer_knowledge_base(db: Session, force_rebuild: bool = False) -> Dict[str, Any]:
    """Extract text from Cancer_KB.pdf, chunk, embed, and persist FAISS vector store."""
    global _KB_VECTORSTORE_CACHE
    settings = get_settings()
    pdf_path = settings.knowledge_base_pdf
    if not pdf_path.exists():
        raise FileNotFoundError(f"Knowledge base PDF not found at {pdf_path}")

    idx_dir = get_kb_index_dir()
    meta_file = idx_dir / "ingestion_meta.json"
    faiss_index_file = idx_dir / "index.faiss"

    if not force_rebuild and faiss_index_file.exists() and meta_file.exists():
        meta = json.loads(meta_file.read_text(encoding="utf-8"))
        return {"status": "already_ingested", **meta}

    reader = PdfReader(str(pdf_path))
    raw_docs: List[Document] = []
    for page_idx, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if len(text) < 40:
            continue
        raw_docs.append(
            Document(
                page_content=text,
                metadata={
                    "source": "Cancer_KB.pdf",
                    "page": page_idx,
                    "cancer_topic": _detect_cancer_topic(text),
                    "knowledge_source": "GENERAL_CANCER_KB",
                },
            )
        )

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=900,
        chunk_overlap=150,
        separators=["\n\n", "\n", ". ", " "],
    )
    chunks = splitter.split_documents(raw_docs)

    embeddings = get_embeddings_model()
    vector_store = FAISS.from_documents(chunks, embeddings)
    vector_store.save_local(str(idx_dir))
    _KB_VECTORSTORE_CACHE = vector_store

    ingested_at = datetime.now(timezone.utc)
    meta = {
        "title": "Cancer: Disease Control Priorities (Third Edition, Vol. 3) - Cancer_KB.pdf",
        "file_path": pdf_path.relative_to(settings.project_root).as_posix(),
        "total_pages": len(reader.pages),
        "non_empty_pages": len(raw_docs),
        "total_chunks": len(chunks),
        "embedding_model": settings.EMBEDDING_MODEL,
        "vector_store_path": idx_dir.relative_to(settings.project_root).as_posix(),
        "ingested_at": ingested_at.isoformat(),
    }
    meta_file.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    existing_doc = (
        db.query(KnowledgeDocument)
        .filter(KnowledgeDocument.file_path == meta["file_path"])
        .first()
    )
    if existing_doc is None:
        existing_doc = KnowledgeDocument(
            title=meta["title"],
            file_path=meta["file_path"],
            total_pages=meta["total_pages"],
            total_chunks=meta["total_chunks"],
            embedding_model=meta["embedding_model"],
            ingestion_status="ingested",
            ingested_at=ingested_at,
        )
        db.add(existing_doc)
    else:
        existing_doc.total_pages = meta["total_pages"]
        existing_doc.total_chunks = meta["total_chunks"]
        existing_doc.embedding_model = meta["embedding_model"]
        existing_doc.ingestion_status = "ingested"
        existing_doc.error_message = None
        existing_doc.ingested_at = ingested_at

    db.commit()
    logger.info("Ingested Cancer_KB.pdf: %d pages, %d chunks", meta["total_pages"], meta["total_chunks"])
    return {"status": "ingested", **meta}


def load_kb_vectorstore() -> Optional[FAISS]:
    """Load persisted FAISS vector store for Cancer_KB.pdf if available."""
    global _KB_VECTORSTORE_CACHE
    if _KB_VECTORSTORE_CACHE is not None:
        return _KB_VECTORSTORE_CACHE
    idx_dir = get_kb_index_dir()
    if not (idx_dir / "index.faiss").exists():
        return None
    embeddings = get_embeddings_model()
    _KB_VECTORSTORE_CACHE = FAISS.load_local(
        str(idx_dir), embeddings, allow_dangerous_deserialization=True
    )
    return _KB_VECTORSTORE_CACHE


def search_general_knowledge(query: str, k: int = 4, cancer_filter: Optional[str] = None) -> List[Dict[str, Any]]:
    """Retrieve relevant passages from Cancer_KB.pdf FAISS index."""
    vs = load_kb_vectorstore()
    if vs is None:
        return []
    docs_with_scores = vs.similarity_search_with_score(query, k=k * 2 if cancer_filter else k)
    results: List[Dict[str, Any]] = []
    for doc, distance in docs_with_scores:
        topic = doc.metadata.get("cancer_topic", "General Oncology")
        if cancer_filter and topic.lower() != cancer_filter.lower() and cancer_filter.lower() not in doc.page_content.lower():
            continue
        results.append(
            {
                "source_type": "GENERAL_CANCER_KB",
                "source": doc.metadata.get("source", "Cancer_KB.pdf"),
                "page": doc.metadata.get("page"),
                "cancer_topic": topic,
                "score": round(float(distance), 4),
                "content": doc.page_content,
            }
        )
        if len(results) >= k:
            break
    return results
