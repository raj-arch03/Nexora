"""Pydantic v2 request and response schemas for Nexora AI V1 (`AI02`).

Follows docs/AI_API_CONTRACTS.md conventions (snake_case, exact strings, unified errors).
No endpoint accepts an `organisation_id` from the client.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

CoordinatorMode = Literal["basic_retrieval", "context_aware", "coordinated"]
MessageRole = Literal["user", "assistant"]
MessageStatus = Literal["answered", "needs_clarification", "abstained", "error"]
ModelClass = Literal["local", "hosted", "fake"]


class AIModelInfo(BaseModel):
    provider: str
    model_id: str
    model_class: ModelClass
    degraded: bool = False
    is_development_placeholder: bool = False
    prompt_version: str = "grounded-v1.0.0"
    latency_ms: int | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None


class EvidenceRef(BaseModel):
    """Structured citation returned from AI03 retrieval tools & persisted per message."""

    id: str
    alias: str
    evidence_type: Literal["calculation", "record", "document", "estimate"]
    source_id: str
    locator: str
    source_module: str | None = None
    evidence_kind: str | None = None
    period: dict[str, Any] | None = None
    as_of: str | None = None
    units: str | None = None
    currency: str | None = None
    data_status: str | None = None
    navigation_url: str | None = None
    content_sha256: str | None = None
    definition_version: str | None = None
    dataset_version: str | None = None
    facts: dict[str, Any] = Field(default_factory=dict)
    limitations: list[str] = Field(default_factory=list)


class ClaimItem(BaseModel):
    """Structured claim verification contract (`AI05`)."""

    claim_index: int
    claim_text: str
    category: str | None = None
    support: Literal["direct", "computed", "contradiction", "no_support"]
    verification_status: str | None = None
    evidence_ids: list[str] = Field(default_factory=list)
    numeric_check_passed: bool | None = None
    reason: str | None = None
    verifier_version: str = "verifier-v1.0.0"


class VerificationSummary(BaseModel):
    """Persisted verification outcome summary for an assistant reply (`AI05`)."""

    verifier_version: str = "verifier-v1.0.0"
    overall_status: str
    answer_status: str
    checks_run: int = 0
    checks_passed: int = 0
    checks_failed: int = 0
    rejected_claims: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    repair_attempted: bool = False


class CreateConversationRequest(BaseModel):
    title: str | None = Field(default=None, max_length=200)

    @field_validator("title")
    @classmethod
    def _strip_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class ChatRequest(BaseModel):
    conversation_id: str | None = None
    message: str = Field(min_length=1, max_length=2000)
    coordinator_mode: CoordinatorMode = "coordinated"

    @field_validator("message")
    @classmethod
    def _reject_blank_message(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Message cannot be empty or whitespace only.")
        return cleaned


class ConversationSummary(BaseModel):
    id: str
    title: str
    reference_date: date
    message_count: int
    last_message_preview: str | None = None
    created_at: datetime
    updated_at: datetime


class ConversationListResponse(BaseModel):
    items: list[ConversationSummary]
    page: int
    page_size: int
    total: int


class MessageResponse(BaseModel):
    id: str
    conversation_id: str
    role: MessageRole
    content: str
    status: MessageStatus | None = None
    structured_query: dict[str, Any] | None = None
    clarifying_question: str | None = None
    clarification_options: list[str] = Field(default_factory=list)
    context_mode: str | None = None
    execution_trace: dict[str, Any] | None = None
    abstention_reason: str | None = None
    limitations: list[str] = Field(default_factory=list)
    claims: list[ClaimItem] = Field(default_factory=list)
    evidence: list[EvidenceRef] = Field(default_factory=list)
    verification: VerificationSummary | None = None
    model_info: AIModelInfo | None = None
    created_at: datetime


class ConversationDetailResponse(BaseModel):
    id: str
    title: str
    reference_date: date
    state: dict[str, Any]
    created_at: datetime
    updated_at: datetime
    messages: list[MessageResponse]


class ChatResponse(BaseModel):
    conversation_id: str
    conversation_title: str
    user_message: MessageResponse
    assistant_message: MessageResponse
    status: MessageStatus
    answer: str
    clarifying_question: str | None = None
    clarification_options: list[str] = Field(default_factory=list)
    context_mode: str | None = None
    execution_trace: dict[str, Any] | None = None
    abstention_reason: str | None = None
    components_invoked: list[str] = Field(default_factory=list)
    claims: list[ClaimItem] = Field(default_factory=list)
    evidence: list[EvidenceRef] = Field(default_factory=list)
    verification: VerificationSummary | None = None
    limitations: list[str] = Field(default_factory=list)
    model_info: AIModelInfo


class DeleteConversationResponse(BaseModel):
    deleted: bool
    conversation_id: str


class RetrievalExecuteRequest(BaseModel):
    tool_name: str = Field(min_length=1, max_length=80)
    arguments: dict[str, Any] = Field(default_factory=dict)


class AIStatusResponse(BaseModel):
    milestone: str
    mode: str
    llm_connected: bool
    rag_connected: bool
    tools_connected: bool
    provider: str
    model_id: str
    model_class: ModelClass
    is_development_placeholder: bool
    workspace_name: str
    is_synthetic: bool
    reference_date: date
    prompt_version: str = "grounded-v1.0.0"
    embedding_model: str | None = None
    embedding_dim: int | None = None
    flags: dict[str, bool | int]
    note: str
