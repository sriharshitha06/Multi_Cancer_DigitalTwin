"""LangChain dual-source RAG chatbot with strict evidence attribution and medical safety."""

from datetime import datetime, timezone
import logging
from typing import Any, Dict, List, Optional

from langchain_core.prompts import ChatPromptTemplate
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import validate_patient_id
from app.models.entities import ChatbotConversation
from app.rag.kb_ingestor import ingest_cancer_knowledge_base, load_kb_vectorstore, search_general_knowledge
from app.rag.patient_retriever import retrieve_patient_context
from app.rag.router import classify_query_route
from app.services.patient_service import get_patient_or_404

logger = logging.getLogger(__name__)

HEALTHCARE_DISCLAIMER = (
    "Research & Educational Decision-Support Disclaimer: This assistant summarizes retrieved "
    "documents from Cancer_KB.pdf and synthetic/stored patient Digital Twin records. It does not "
    "diagnose disease, prescribe treatment, or replace licensed clinical care."
)


def _try_llm_generation(
    query: str,
    route: str,
    patient_id: Optional[str],
    general_evidence: List[Dict[str, Any]],
    patient_evidence: List[Dict[str, Any]],
) -> Optional[str]:
    """Invoke configured LangChain LLM if available; return None if in local evidence-only mode."""
    settings = get_settings()
    provider = (settings.LLM_PROVIDER or "none").lower().strip()
    if provider == "none":
        return None

    context_blocks: List[str] = []
    if patient_evidence:
        context_blocks.append(
            f"[PATIENT-SPECIFIC EVIDENCE FOR {patient_id}]\n"
            + "\n".join(f"- ({item['section']}): {item['content']}" for item in patient_evidence)
        )
    if general_evidence:
        context_blocks.append(
            "[GENERAL CANCER KNOWLEDGE BASE (Cancer_KB.pdf)]\n"
            + "\n".join(
                f"- (Page {item.get('page')} | {item.get('cancer_topic')}): {item['content']}"
                for item in general_evidence
            )
        )
    context_text = "\n\n".join(context_blocks) or "No supporting evidence retrieved."

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "You are a clinical research assistant inside the Multi-Cancer Explainable Digital Twin Framework. "
                "Answer ONLY using the provided evidence. Never invent medical facts, lab values, or citations. "
                "If information is missing, explicitly state it is unavailable. Never diagnose or prescribe treatment.",
            ),
            (
                "human",
                "Route: {route}\nPatient ID: {patient_id}\nQuestion: {query}\n\nRetrieved Evidence:\n{context}",
            ),
        ]
    )

    try:
        if provider == "openai" and settings.OPENAI_API_KEY:
            from langchain_community.chat_models import ChatOpenAI  # type: ignore

            llm = ChatOpenAI(model=settings.OPENAI_MODEL, api_key=settings.OPENAI_API_KEY, temperature=0.1)
            msg = (prompt | llm).invoke(
                {
                    "route": route,
                    "patient_id": patient_id or "None selected",
                    "query": query,
                    "context": context_text,
                }
            )
            return str(msg.content)
        if provider == "ollama":
            from langchain_community.chat_models import ChatOllama

            llm = ChatOllama(
                base_url=settings.OLLAMA_BASE_URL,
                model=settings.OLLAMA_MODEL,
                temperature=0.1,
            )
            msg = (prompt | llm).invoke(
                {
                    "route": route,
                    "patient_id": patient_id or "None selected",
                    "query": query,
                    "context": context_text,
                }
            )
            return str(msg.content)
    except Exception as exc:
        logger.warning("Configured LLM provider '%s' failed (%s); falling back to evidence synthesis.", provider, exc)
    return None


def _synthesize_grounded_response(
    query: str,
    route: str,
    patient_id: Optional[str],
    general_evidence: List[Dict[str, Any]],
    patient_evidence: List[Dict[str, Any]],
) -> str:
    """Produce a transparent, non-hallucinated response grounded strictly in retrieved evidence."""
    sections: List[str] = [f"Query Routing Classification: `{route}`"]

    if route in {"patient_specific", "hybrid"}:
        if not patient_id:
            sections.append(
                "Patient-Specific Context: No patient is currently selected. Select a patient ID to inspect patient-specific Digital Twin records."
            )
        elif patient_evidence:
            lines = [f"Patient-Specific Digital Twin Evidence ({patient_id}):"]
            for item in patient_evidence:
                lines.append(f"- [{item['section']}] {item['content']}")
            sections.append("\n".join(lines))
        else:
            sections.append(f"Patient-Specific Digital Twin Evidence ({patient_id}): No matching patient records were found.")

    if route in {"general_cancer", "hybrid"}:
        if general_evidence:
            lines = ["General Cancer Knowledge Base Evidence (Cancer_KB.pdf):"]
            for item in general_evidence:
                snippet = item["content"].replace("\n", " ").strip()
                if len(snippet) > 360:
                    snippet = snippet[:360].rsplit(" ", 1)[0] + "..."
                lines.append(
                    f"- [Page {item.get('page')} | {item.get('cancer_topic')}] {snippet}"
                )
            sections.append("\n".join(lines))
        else:
            sections.append(
                "General Cancer Knowledge Base Evidence: No indexed passages found. Run Knowledge Base ingestion first if not yet indexed."
            )

    sections.append(
        "Note: Generated in local evidence-grounded mode (configure OPENAI_API_KEY or OLLAMA in .env for external LLM phrasing)."
    )
    return "\n\n".join(sections)


def run_rag_chat(
    db: Session,
    query: str,
    patient_id: Optional[str] = None,
    session_id: str = "default-session",
) -> Dict[str, Any]:
    """Classify query, retrieve from isolated general and/or patient sources, and return grounded answer."""
    validated_pid: Optional[str] = None
    cancer_filter: Optional[str] = None
    if patient_id:
        validated_pid = validate_patient_id(patient_id)
        patient = get_patient_or_404(db, validated_pid)
        cancer_filter = patient.cancer_type

    route = classify_query_route(query, validated_pid)

    general_evidence: List[Dict[str, Any]] = []
    patient_evidence: List[Dict[str, Any]] = []

    if route in {"general_cancer", "hybrid"}:
        if load_kb_vectorstore() is None:
            try:
                ingest_cancer_knowledge_base(db, force_rebuild=False)
            except Exception as exc:
                logger.warning("On-demand KB ingestion failed: %s", exc)
        general_evidence = search_general_knowledge(
            query=query,
            k=4,
            cancer_filter=cancer_filter if route == "hybrid" else None,
        )

    if route in {"patient_specific", "hybrid"} and validated_pid:
        patient_evidence = retrieve_patient_context(db, validated_pid, query, k=4)

    llm_answer = _try_llm_generation(query, route, validated_pid, general_evidence, patient_evidence)
    generated_answer = (
        llm_answer
        if llm_answer is not None
        else _synthesize_grounded_response(query, route, validated_pid, general_evidence, patient_evidence)
    )

    retrieved_sources = [
        {
            "source_type": item["source_type"],
            "label": f"Cancer_KB.pdf p.{item.get('page')} ({item.get('cancer_topic')})",
            "page": item.get("page"),
            "excerpt": item["content"][:280],
        }
        for item in general_evidence
    ] + [
        {
            "source_type": item["source_type"],
            "label": f"Patient {item['patient_id']} -> {item['section']}",
            "patient_id": item["patient_id"],
            "excerpt": item["content"][:280],
        }
        for item in patient_evidence
    ]

    now = datetime.now(timezone.utc)
    conv = ChatbotConversation(
        patient_id=validated_pid,
        session_id=session_id,
        query=query,
        query_route=route,
        response=generated_answer,
        retrieved_sources=retrieved_sources,
        created_at=now,
    )
    db.add(conv)
    db.commit()

    return {
        "patient_id": validated_pid,
        "session_id": session_id,
        "query": query,
        "query_route": route,
        "evidence_summary": {
            "general_kb_passages": len(general_evidence),
            "patient_records_used": len(patient_evidence),
            "isolated_to_patient_id": validated_pid,
        },
        "generated_answer": generated_answer,
        "retrieved_sources": retrieved_sources,
        "disclaimer": HEALTHCARE_DISCLAIMER,
        "created_at": now,
    }
