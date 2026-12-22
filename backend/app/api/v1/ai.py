"""Nexora AI V1 conversational foundation API endpoints (`/api/v1/ai/*`, `AI02`).

Layer rule: thin routers only — delegate to `app.ai.service`.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.ai import service
from app.ai.evidence import RetrievalResult, RetrievalToolSpec
from app.ai.retrieval.registry import execute_retrieval_tool, list_retrieval_tools
from app.config.database import get_db
from app.schemas.ai import (
    AIStatusResponse,
    ChatRequest,
    ChatResponse,
    ConversationDetailResponse,
    ConversationListResponse,
    CreateConversationRequest,
    DeleteConversationResponse,
    RetrievalExecuteRequest,
)

router = APIRouter(prefix="/ai", tags=["ai"])

DbSession = Annotated[Session, Depends(get_db)]
PageParam = Annotated[int, Query(ge=1)]
PageSizeParam = Annotated[int, Query(ge=1, le=100)]


@router.get("/status", response_model=AIStatusResponse)
def get_status(db: DbSession) -> AIStatusResponse:
    return service.get_ai_status(db)


@router.post(
    "/conversations",
    response_model=ConversationDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_conversation(
    payload: CreateConversationRequest,
    db: DbSession,
) -> ConversationDetailResponse:
    return service.create_conversation(db, payload)


@router.get("/conversations", response_model=ConversationListResponse)
def list_conversations(
    db: DbSession,
    page: PageParam = 1,
    page_size: PageSizeParam = 20,
) -> ConversationListResponse:
    return service.list_conversations(db, page=page, page_size=page_size)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailResponse)
def get_conversation(
    conversation_id: str,
    db: DbSession,
) -> ConversationDetailResponse:
    return service.get_conversation_detail(db, conversation_id)


@router.delete("/conversations/{conversation_id}", response_model=DeleteConversationResponse)
def delete_conversation(
    conversation_id: str,
    db: DbSession,
) -> DeleteConversationResponse:
    return service.delete_conversation(db, conversation_id)


@router.post("/chat", response_model=ChatResponse)
def chat(payload: ChatRequest, db: DbSession) -> ChatResponse:
    return service.send_chat_message(db, payload)


@router.get("/retrieval/tools", response_model=list[RetrievalToolSpec])
def get_retrieval_tools() -> list[RetrievalToolSpec]:
    return list_retrieval_tools()


@router.post("/retrieval/execute", response_model=RetrievalResult)
def run_retrieval_tool(payload: RetrievalExecuteRequest, db: DbSession) -> RetrievalResult:
    return execute_retrieval_tool(db, payload.tool_name, payload.arguments)
