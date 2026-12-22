"""Application service for Nexora AI V1 (`AI02` persistence + `AI03` retrieval + `AI04` LLM).

Layer rule: thin routers call this service; service owns transaction boundaries,
delegates SQL to `app.repositories.ai`, uses `generate_grounded_answer` for live
LLM responses, and NEVER hides real provider failures behind placeholder text.
"""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from sqlalchemy.orm import Session

from app.ai.evidence import EvidenceItem
from app.ai.generator import GROUNDED_PROMPT_VERSION, generate_grounded_answer
from app.ai.orchestrator import ChatOrchestrator, DevelopmentPlaceholderOrchestrator
from app.ai.providers.base import LLMProvider
from app.ai.providers.factory import get_llm_provider
from app.config.settings import get_settings
from app.core.exceptions import NotFoundError, ValidationFailedError
from app.models.ai import AIMessage
from app.repositories import ai as repo
from app.schemas.ai import (
    AIModelInfo,
    AIStatusResponse,
    ChatRequest,
    ChatResponse,
    ClaimItem,
    ConversationDetailResponse,
    ConversationListResponse,
    ConversationSummary,
    CreateConversationRequest,
    DeleteConversationResponse,
    EvidenceRef,
    MessageResponse,
    MessageStatus,
    ModelClass,
    VerificationSummary,
)
from app.services.finance_reporting import get_reference_date, resolve_workspace

_PLACEHOLDER_ORCHESTRATOR: ChatOrchestrator = DevelopmentPlaceholderOrchestrator()
logger = logging.getLogger(__name__)


def _parse_uuid(raw: str, field_name: str) -> uuid.UUID:
    try:
        return uuid.UUID(raw)
    except ValueError as exc:
        raise ValidationFailedError(
            f"Invalid UUID for `{field_name}`.",
            details={field_name: raw},
        ) from exc


def _derive_title(message: str) -> str:
    compact = " ".join(message.split())
    if len(compact) <= 64:
        return compact
    return compact[:61].rstrip() + "…"


def _ev_type(ev: EvidenceItem) -> Literal["calculation", "record", "document", "estimate"]:
    if ev.evidence_kind == "document_passage":
        return "document"
    if ev.evidence_kind == "forecast_estimate":
        return "estimate"
    if ev.evidence_kind == "period_metric":
        return "calculation"
    return "record"


def _ev_locator(ev: EvidenceItem) -> str:
    if ev.evidence_kind == "document_passage":
        return str(ev.facts.get("locator") or ev.source_ref)
    if ev.period is not None:
        base = f"period=[{ev.period.start},{ev.period.end_exclusive})"
        return f"{base}; as_of={ev.as_of}" if ev.as_of else base
    return f"as_of={ev.as_of}" if ev.as_of else ev.source_ref


def _evidence_to_ref(ev: EvidenceItem) -> EvidenceRef:
    return EvidenceRef(
        id=ev.evidence_id,
        alias=ev.evidence_id,
        evidence_type=_ev_type(ev),
        source_id=ev.source_ref,
        locator=_ev_locator(ev),
        source_module=ev.source_module,
        evidence_kind=ev.evidence_kind,
        period=ev.period.model_dump(mode="json") if ev.period else None,
        as_of=ev.as_of.isoformat() if ev.as_of else None,
        units=ev.units,
        currency=ev.currency,
        data_status=ev.data_status,
        navigation_url=ev.navigation_url,
        content_sha256=ev.content_sha256,
        definition_version=ev.definition_version,
        dataset_version=ev.dataset_version,
        facts=ev.facts,
        limitations=ev.limitations,
    )


def _to_message_response(msg: AIMessage) -> MessageResponse:
    model_info: AIModelInfo | None = None
    evidence_refs: list[EvidenceRef] = []
    claim_items: list[ClaimItem] = []
    verification_summary: VerificationSummary | None = None
    clarification_options: list[str] = []
    context_mode: str | None = None
    execution_trace: dict[str, Any] | None = None
    if msg.role == "assistant":
        cfg = msg.config_snapshot or {}
        raw_opts = cfg.get("clarification_options")
        if isinstance(raw_opts, list):
            clarification_options = [str(o) for o in raw_opts]
        raw_cm = cfg.get("context_mode")
        if isinstance(raw_cm, str):
            context_mode = raw_cm
        raw_trace = cfg.get("execution_trace")
        if isinstance(raw_trace, dict):
            execution_trace = raw_trace
        raw_class = msg.model_class or "fake"
        model_class: ModelClass = (
            "local"
            if raw_class == "local"
            else "hosted"
            if raw_class == "hosted"
            else "fake"
        )
        raw_lat = cfg.get("latency_ms")
        raw_pt = cfg.get("prompt_tokens")
        raw_ct = cfg.get("completion_tokens")
        model_info = AIModelInfo(
            provider=msg.model_provider or "development_placeholder",
            model_id=msg.model_id or "ai02-echo-foundation",
            model_class=model_class,
            degraded=msg.degraded,
            is_development_placeholder=bool(cfg.get("is_development_placeholder", False)),
            prompt_version=str(cfg.get("prompt_version", GROUNDED_PROMPT_VERSION)),
            latency_ms=int(raw_lat) if isinstance(raw_lat, int) else None,
            prompt_tokens=int(raw_pt) if isinstance(raw_pt, int) else None,
            completion_tokens=int(raw_ct) if isinstance(raw_ct, int) else None,
        )
        saved_evs = cfg.get("evidence")
        if isinstance(saved_evs, list):
            for raw_ev in saved_evs:
                if isinstance(raw_ev, dict):
                    try:
                        evidence_refs.append(EvidenceRef.model_validate(raw_ev))
                    except Exception:
                        logger.warning("Skipping invalid stored evidence payload")
        saved_claims = cfg.get("claims")
        if isinstance(saved_claims, list):
            for raw_cl in saved_claims:
                if isinstance(raw_cl, dict):
                    try:
                        claim_items.append(ClaimItem.model_validate(raw_cl))
                    except Exception:
                        logger.warning("Skipping invalid stored claim payload")
        saved_ver = cfg.get("verification")
        if isinstance(saved_ver, dict):
            try:
                verification_summary = VerificationSummary.model_validate(saved_ver)
            except Exception:
                logger.warning("Skipping invalid stored verification payload")

    raw_status = msg.status
    typed_status: MessageStatus | None = None
    if raw_status == "answered":
        typed_status = "answered"
    elif raw_status == "needs_clarification":
        typed_status = "needs_clarification"
    elif raw_status == "abstained":
        typed_status = "abstained"
    elif raw_status == "error":
        typed_status = "error"

    return MessageResponse(
        id=str(msg.id),
        conversation_id=str(msg.conversation_id),
        role="user" if msg.role == "user" else "assistant",
        content=msg.content,
        status=typed_status,
        structured_query=msg.structured_query,
        clarifying_question=msg.clarifying_question,
        clarification_options=clarification_options,
        context_mode=context_mode,
        execution_trace=execution_trace,
        abstention_reason=msg.abstention_reason,
        limitations=list(msg.limitations or []),
        claims=claim_items,
        evidence=evidence_refs,
        verification=verification_summary,
        model_info=model_info,
        created_at=msg.created_at,
    )


def get_ai_status(session: Session) -> AIStatusResponse:
    org = resolve_workspace(session)
    settings = get_settings()
    provider_name = settings.llm_provider.strip().lower()

    if provider_name == "placeholder":
        mode = "development_placeholder"
        model_id = "ai02-echo-foundation"
        model_class: ModelClass = "fake"
        llm_connected = False
        is_placeholder = True
        note = (
            "Explicit development placeholder mode (LLM_PROVIDER=placeholder). "
            "No LLM call is executed."
        )
    elif provider_name == "fake":
        mode = "mock_llm"
        model_id = "fake-grounded-v1"
        model_class = "fake"
        llm_connected = False
        is_placeholder = True
        note = (
            "Mock LLM test provider active (LLM_PROVIDER=fake). Configure "
            "LLM_PROVIDER=local_openai_compatible with Ollama for real answers."
        )
    else:
        mode = "grounded_llm"
        model_id = settings.llm_model
        model_class = "local" if provider_name == "local_openai_compatible" else "hosted"
        llm_connected = True
        is_placeholder = False
        note = (
            f"AI07 coordinated multi-component RAG active via {provider_name} ({model_id}, "
            f"prompt {GROUNDED_PROMPT_VERSION}, verifier-v1.0.0) across 5 specialized analysts, "
            f"14 structured tools, and hybrid document RAG "
            f"({settings.embedding_model}, {settings.embedding_dim}-dim)."
        )

    from app.modules.documents.service import get_indexed_document_count

    indexed_docs = get_indexed_document_count(session)

    return AIStatusResponse(
        milestone="AI07",
        mode=mode,
        llm_connected=llm_connected,
        rag_connected=indexed_docs > 0,
        tools_connected=True,
        provider=provider_name,
        model_id=model_id,
        model_class=model_class,
        is_development_placeholder=is_placeholder,
        workspace_name=f"{org.name} (Synthetic Demo)" if org.is_synthetic else org.name,
        is_synthetic=org.is_synthetic,
        reference_date=get_reference_date(),
        prompt_version=GROUNDED_PROMPT_VERSION,
        embedding_model=settings.embedding_model,
        embedding_dim=settings.embedding_dim,
        flags={
            "rag_use_vector": settings.rag_use_vector,
            "rag_use_lexical": settings.rag_use_lexical,
            "rag_use_structured_tools": True,
            "rag_use_context_manager": settings.rag_use_context_manager,
            "rag_use_reranker": settings.rag_use_reranker,
            "rag_use_verifier": settings.rag_use_verifier,
            "rag_allow_abstain": settings.rag_allow_abstain,
            "rrf_k": settings.rrf_k,
        },
        note=note,
    )


def create_conversation(
    session: Session,
    req: CreateConversationRequest,
) -> ConversationDetailResponse:
    org = resolve_workspace(session)
    conv = repo.create_conversation(
        session=session,
        organisation_id=org.id,
        title=req.title or "New conversation",
        reference_date=get_reference_date(),
        state={},
    )
    session.commit()
    return ConversationDetailResponse(
        id=str(conv.id),
        title=conv.title,
        reference_date=conv.reference_date,
        state=conv.state,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=[],
    )


def list_conversations(
    session: Session,
    page: int = 1,
    page_size: int = 20,
) -> ConversationListResponse:
    org = resolve_workspace(session)
    rows, total = repo.list_conversations(session, org.id, page=page, page_size=page_size)
    return ConversationListResponse(
        items=[
            ConversationSummary(
                id=str(conv.id),
                title=conv.title,
                reference_date=conv.reference_date,
                message_count=cnt,
                last_message_preview=preview,
                created_at=conv.created_at,
                updated_at=conv.updated_at,
            )
            for conv, cnt, preview in rows
        ],
        page=page,
        page_size=page_size,
        total=total,
    )


def get_conversation_detail(
    session: Session,
    conversation_id: str,
) -> ConversationDetailResponse:
    org = resolve_workspace(session)
    cid = _parse_uuid(conversation_id, "conversation_id")
    conv = repo.get_conversation(session, org.id, cid)
    if conv is None:
        raise NotFoundError(
            "Conversation not found.",
            details={"conversation_id": conversation_id},
        )
    msgs = repo.list_messages_for_conversation(session, org.id, conv.id)
    return ConversationDetailResponse(
        id=str(conv.id),
        title=conv.title,
        reference_date=conv.reference_date,
        state=conv.state,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=[_to_message_response(m) for m in msgs],
    )


def delete_conversation(
    session: Session,
    conversation_id: str,
) -> DeleteConversationResponse:
    org = resolve_workspace(session)
    cid = _parse_uuid(conversation_id, "conversation_id")
    deleted = repo.delete_conversation(session, org.id, cid)
    if not deleted:
        raise NotFoundError(
            "Conversation not found.",
            details={"conversation_id": conversation_id},
        )
    session.commit()
    return DeleteConversationResponse(deleted=True, conversation_id=conversation_id)


def send_chat_message(
    session: Session,
    req: ChatRequest,
    orchestrator: ChatOrchestrator | None = None,
    llm_provider: LLMProvider | None = None,
) -> ChatResponse:
    org = resolve_workspace(session)
    settings = get_settings()

    if req.conversation_id is None:
        conv = repo.create_conversation(
            session=session,
            organisation_id=org.id,
            title=_derive_title(req.message),
            reference_date=get_reference_date(),
            state={},
        )
        prior_msgs: list[AIMessage] = []
    else:
        cid = _parse_uuid(req.conversation_id, "conversation_id")
        existing = repo.get_conversation(session, org.id, cid)
        if existing is None:
            raise NotFoundError(
                "Conversation not found.",
                details={"conversation_id": req.conversation_id},
            )
        conv = existing
        prior_msgs = repo.list_messages_for_conversation(session, org.id, conv.id)
        if not prior_msgs and conv.title == "New conversation":
            conv.title = _derive_title(req.message)

    user_ts = datetime.now(UTC)
    assistant_ts = user_ts + timedelta(microseconds=1)

    # Explicit opt-in placeholder path (`LLM_PROVIDER=placeholder` or injected test orchestrator).
    if orchestrator is not None or settings.llm_provider.strip().lower() == "placeholder":
        active_orch = orchestrator or _PLACEHOLDER_ORCHESTRATOR
        result = active_orch.respond(
            user_message=req.message,
            coordinator_mode=req.coordinator_mode,
            conversation_state=conv.state or {},
        )
        user_msg = repo.add_message(
            session,
            organisation_id=org.id,
            conversation_id=conv.id,
            role="user",
            content=req.message,
            created_at=user_ts,
        )
        info = result.model_info
        assistant_msg = repo.add_message(
            session,
            organisation_id=org.id,
            conversation_id=conv.id,
            role="assistant",
            content=result.content,
            status=result.status,
            structured_query=result.structured_query,
            clarifying_question=result.clarifying_question,
            abstention_reason=result.abstention_reason,
            limitations=result.limitations,
            model_provider=info.provider,
            model_id=info.model_id,
            model_class=info.model_class,
            degraded=info.degraded,
            config_snapshot={
                "is_development_placeholder": info.is_development_placeholder,
                "prompt_version": info.prompt_version,
                "coordinator_mode": req.coordinator_mode,
                "milestone": "AI02",
                "evidence": [],
            },
            created_at=assistant_ts,
        )
        repo.touch_conversation(session, conv, assistant_ts)
        session.commit()
        return ChatResponse(
            conversation_id=str(conv.id),
            conversation_title=conv.title,
            user_message=_to_message_response(user_msg),
            assistant_message=_to_message_response(assistant_msg),
            status=result.status,
            answer=result.content,
            clarifying_question=result.clarifying_question,
            abstention_reason=result.abstention_reason,
            components_invoked=result.components_invoked,
            claims=[],
            evidence=[],
            limitations=result.limitations,
            model_info=info,
        )

    # AI04 Grounded LLM generation path. Note: real LLM errors (503) propagate BEFORE commit
    # so failures are unmistakable in the UI and never masked by placeholder answers.
    active_provider = llm_provider or get_llm_provider(settings)
    history_pairs = [(m.role, m.content) for m in prior_msgs]
    gen = generate_grounded_answer(
        session=session,
        provider=active_provider,
        question=req.message,
        conversation_history=history_pairs,
        conversation_state=conv.state or {},
        temperature=settings.llm_temperature,
        coordinator_mode=req.coordinator_mode,
        conversation_id=str(conv.id),
    )

    ev_refs = [_evidence_to_ref(ev) for ev in gen.evidence]
    is_mock = gen.model_class == "fake"
    info = AIModelInfo(
        provider=gen.provider,
        model_id=gen.model_id,
        model_class=gen.model_class,
        degraded=False,
        is_development_placeholder=is_mock,
        prompt_version=gen.prompt_version,
        latency_ms=gen.latency_ms,
        prompt_tokens=gen.prompt_tokens,
        completion_tokens=gen.completion_tokens,
    )

    user_msg = repo.add_message(
        session,
        organisation_id=org.id,
        conversation_id=conv.id,
        role="user",
        content=req.message,
        created_at=user_ts,
    )
    ver_claims = (
        [
            ClaimItem(
                claim_index=c.claim_index,
                claim_text=c.claim_text,
                category=c.category,
                support=c.support,
                verification_status=c.verification_status,
                evidence_ids=c.evidence_ids,
                numeric_check_passed=c.numeric_check_passed,
                reason=c.reason,
                verifier_version=c.verifier_version,
            )
            for c in gen.verification.claims
        ]
        if gen.verification is not None
        else []
    )
    ver_summary = (
        VerificationSummary(
            verifier_version=gen.verification.verifier_version,
            overall_status=gen.verification.overall_status,
            answer_status=gen.verification.answer_status,
            checks_run=gen.verification.checks_run,
            checks_passed=gen.verification.checks_passed,
            checks_failed=gen.verification.checks_failed,
            rejected_claims=gen.verification.rejected_claims,
            warnings=gen.verification.warnings,
            repair_attempted=gen.verification.repair_attempted,
        )
        if gen.verification is not None
        else None
    )

    snapshot: dict[str, Any] = {
        "is_development_placeholder": is_mock,
        "prompt_version": gen.prompt_version,
        "coordinator_mode": req.coordinator_mode,
        "milestone": "AI07",
        "context_mode": gen.context_mode,
        "clarification_options": gen.clarification_options,
        "execution_trace": gen.execution_trace,
        "latency_ms": gen.latency_ms,
        "prompt_tokens": gen.prompt_tokens,
        "completion_tokens": gen.completion_tokens,
        "cited_evidence_ids": gen.cited_evidence_ids,
        "evidence": [r.model_dump(mode="json") for r in ev_refs],
        "claims": [c.model_dump(mode="json") for c in ver_claims],
        "verification": ver_summary.model_dump(mode="json") if ver_summary else None,
    }
    assistant_msg = repo.add_message(
        session,
        organisation_id=org.id,
        conversation_id=conv.id,
        role="assistant",
        content=gen.answer,
        status=gen.status,
        structured_query=gen.structured_query,
        clarifying_question=gen.clarifying_question,
        abstention_reason=gen.abstention_reason,
        limitations=gen.limitations,
        model_provider=gen.provider,
        model_id=gen.model_id,
        model_class=gen.model_class,
        degraded=False,
        config_snapshot=snapshot,
        created_at=assistant_ts,
    )
    conv.state = gen.updated_state
    repo.touch_conversation(session, conv, assistant_ts)
    session.commit()

    return ChatResponse(
        conversation_id=str(conv.id),
        conversation_title=conv.title,
        user_message=_to_message_response(user_msg),
        assistant_message=_to_message_response(assistant_msg),
        status=gen.status,
        answer=gen.answer,
        clarifying_question=gen.clarifying_question,
        clarification_options=gen.clarification_options,
        context_mode=gen.context_mode,
        execution_trace=gen.execution_trace,
        abstention_reason=gen.abstention_reason,
        components_invoked=gen.components_invoked,
        claims=ver_claims,
        evidence=ev_refs,
        verification=ver_summary,
        limitations=gen.limitations,
        model_info=info,
    )
