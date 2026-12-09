"""Dual-source RAG chatbot endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.security import validate_patient_id
from app.core.auth import Principal, get_current_user
from app.database.session import get_db
from app.models.entities import ChatbotConversation
from app.rag.chatbot import run_rag_chat
from app.schemas.schemas import ChatRequest, ChatResponse

router = APIRouter(tags=["AI Chatbot"])


@router.post("/api/chat", response_model=ChatResponse)
def chat_endpoint(
    payload: ChatRequest,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_user),
):
    if not principal.is_admin:
        if payload.patient_id and payload.patient_id != principal.patient_id:
            raise HTTPException(status_code=404, detail="Resource not found.")
        payload.patient_id = principal.patient_id
    return run_rag_chat(
        db=db,
        query=payload.query,
        patient_id=payload.patient_id,
        session_id=payload.session_id,
    )


@router.get("/api/chat/history")
def chat_history_endpoint(
    patient_id: Optional[str] = Query(default=None),
    session_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_user),
):
    query = db.query(ChatbotConversation)
    if not principal.is_admin:
        if patient_id and patient_id != principal.patient_id:
            raise HTTPException(status_code=404, detail="Resource not found.")
        patient_id = principal.patient_id
    if patient_id:
        pid = validate_patient_id(patient_id)
        query = query.filter(ChatbotConversation.patient_id == pid)
    if session_id:
        query = query.filter(ChatbotConversation.session_id == session_id)
    rows = query.order_by(ChatbotConversation.created_at.asc()).limit(100).all()
    return [
        {
            "message_id": r.message_id,
            "patient_id": r.patient_id,
            "session_id": r.session_id,
            "query": r.query,
            "query_route": r.query_route,
            "response": r.response,
            "retrieved_sources": r.retrieved_sources,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
