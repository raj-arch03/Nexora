"""SQLAlchemy repository for Nexora AI V1 conversations and messages (`AI02`).

Layer rule: repositories build parameterised SQLAlchemy queries only.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.ai import AIConversation, AIMessage


def create_conversation(
    session: Session,
    organisation_id: uuid.UUID,
    title: str,
    reference_date: date,
    state: dict[str, Any] | None = None,
) -> AIConversation:
    now = datetime.now(UTC)
    conv = AIConversation(
        id=uuid.uuid4(),
        organisation_id=organisation_id,
        title=title,
        state=state or {},
        reference_date=reference_date,
        created_at=now,
        updated_at=now,
    )
    session.add(conv)
    session.flush()
    return conv


def get_conversation(
    session: Session,
    organisation_id: uuid.UUID,
    conversation_id: uuid.UUID,
) -> AIConversation | None:
    return session.execute(
        select(AIConversation).where(
            AIConversation.organisation_id == organisation_id,
            AIConversation.id == conversation_id,
        )
    ).scalar_one_or_none()


def list_conversations(
    session: Session,
    organisation_id: uuid.UUID,
    page: int,
    page_size: int,
) -> tuple[list[tuple[AIConversation, int, str | None]], int]:
    """Return `(conversation, message_count, last_message_preview)` newest-first."""
    total = int(
        session.execute(
            select(func.count(AIConversation.id)).where(
                AIConversation.organisation_id == organisation_id
            )
        ).scalar_one()
    )
    offset = (page - 1) * page_size
    convs = list(
        session.execute(
            select(AIConversation)
            .where(AIConversation.organisation_id == organisation_id)
            .order_by(AIConversation.updated_at.desc(), AIConversation.created_at.desc())
            .offset(offset)
            .limit(page_size)
        )
        .scalars()
        .all()
    )
    if not convs:
        return [], total

    conv_ids = [c.id for c in convs]
    count_rows = session.execute(
        select(AIMessage.conversation_id, func.count(AIMessage.id))
        .where(
            AIMessage.organisation_id == organisation_id,
            AIMessage.conversation_id.in_(conv_ids),
        )
        .group_by(AIMessage.conversation_id)
    ).all()
    counts = {cid: int(cnt) for cid, cnt in count_rows}

    # Fetch latest message preview per conversation cleanly without complex window SQL.
    all_msgs = session.execute(
        select(AIMessage.conversation_id, AIMessage.content)
        .where(
            AIMessage.organisation_id == organisation_id,
            AIMessage.conversation_id.in_(conv_ids),
        )
        .order_by(AIMessage.created_at.desc())
    ).all()
    previews: dict[uuid.UUID, str] = {}
    for cid, content in all_msgs:
        if cid not in previews:
            snippet = " ".join(str(content).split())
            previews[cid] = snippet[:120] + ("…" if len(snippet) > 120 else "")

    return [(c, counts.get(c.id, 0), previews.get(c.id)) for c in convs], total


def delete_conversation(
    session: Session,
    organisation_id: uuid.UUID,
    conversation_id: uuid.UUID,
) -> bool:
    conv = get_conversation(session, organisation_id, conversation_id)
    if conv is None:
        return False
    session.delete(conv)
    session.flush()
    return True


def add_message(
    session: Session,
    *,
    organisation_id: uuid.UUID,
    conversation_id: uuid.UUID,
    role: str,
    content: str,
    status: str | None = None,
    structured_query: dict[str, Any] | None = None,
    clarifying_question: str | None = None,
    abstention_reason: str | None = None,
    limitations: list[str] | None = None,
    model_provider: str | None = None,
    model_id: str | None = None,
    model_class: str | None = None,
    degraded: bool = False,
    config_snapshot: dict[str, Any] | None = None,
    created_at: datetime | None = None,
) -> AIMessage:
    msg = AIMessage(
        id=uuid.uuid4(),
        organisation_id=organisation_id,
        conversation_id=conversation_id,
        role=role,
        content=content,
        status=status,
        structured_query=structured_query,
        clarifying_question=clarifying_question,
        abstention_reason=abstention_reason,
        limitations=limitations or [],
        model_provider=model_provider,
        model_id=model_id,
        model_class=model_class,
        degraded=degraded,
        config_snapshot=config_snapshot or {},
        created_at=created_at or datetime.now(UTC),
    )
    session.add(msg)
    session.flush()
    return msg


def list_messages_for_conversation(
    session: Session,
    organisation_id: uuid.UUID,
    conversation_id: uuid.UUID,
) -> list[AIMessage]:
    return list(
        session.execute(
            select(AIMessage)
            .where(
                AIMessage.organisation_id == organisation_id,
                AIMessage.conversation_id == conversation_id,
            )
            .order_by(AIMessage.created_at.asc(), AIMessage.id.asc())
        )
        .scalars()
        .all()
    )


def touch_conversation(session: Session, conv: AIConversation, when: datetime) -> None:
    conv.updated_at = when
    session.flush()
