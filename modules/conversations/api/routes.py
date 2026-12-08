"""Conversations API routes for thread listing, takeover, and manual operator replies."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from apps.api.dependencies import get_whatsapp_gateway, require_permission
from modules.conversations.api.schemas import (
    ConversationDetailOut,
    ConversationSummaryOut,
    MessageOut,
    SendOperatorMessageRequest,
)
from modules.conversations.application.services import ConversationService
from modules.integrations.whatsapp.contracts import WhatsAppGateway
from modules.users.domain.entities import AuthenticatedUser
from shared.database.session import get_db
from shared.schemas.api import ApiResponse, PaginatedData, PaginatedMeta, ok
from shared.security.rbac import Permission

router = APIRouter(prefix="/conversations", tags=["conversations"])


@router.get("", response_model=ApiResponse[PaginatedData[ConversationSummaryOut]])
def list_conversations(
    _user: Annotated[AuthenticatedUser, Depends(require_permission(Permission.VIEW_CONVERSATIONS))],
    db: Annotated[Session, Depends(get_db)],
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> ApiResponse[PaginatedData[ConversationSummaryOut]]:
    """List WhatsApp/messaging conversation threads ordered by recent activity."""
    items, total = ConversationService(db).list_conversations(
        status=status,
        limit=limit,
        offset=offset,
    )
    return ok(
        PaginatedData(
            items=[ConversationSummaryOut.model_validate(item) for item in items],
            meta=PaginatedMeta(total=total, limit=limit, offset=offset),
        )
    )


@router.get("/{conversation_id}", response_model=ApiResponse[ConversationDetailOut])
def get_conversation(
    conversation_id: UUID,
    _user: Annotated[AuthenticatedUser, Depends(require_permission(Permission.VIEW_CONVERSATIONS))],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[ConversationDetailOut]:
    """Fetch conversation thread and chronological message history."""
    conv = ConversationService(db).get_conversation(conversation_id)
    return ok(ConversationDetailOut.model_validate(conv))


@router.post("/{conversation_id}/takeover", response_model=ApiResponse[ConversationDetailOut])
def takeover_conversation(
    conversation_id: UUID,
    user: Annotated[AuthenticatedUser, Depends(require_permission(Permission.VIEW_CONVERSATIONS))],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[ConversationDetailOut]:
    """Switch conversation into human_takeover mode so AI stops auto-replying."""
    conv = ConversationService(db).takeover(conversation_id, operator=user)
    return ok(ConversationDetailOut.model_validate(conv))


@router.post("/{conversation_id}/messages", response_model=ApiResponse[MessageOut])
def send_operator_message(
    conversation_id: UUID,
    body: SendOperatorMessageRequest,
    user: Annotated[AuthenticatedUser, Depends(require_permission(Permission.VIEW_CONVERSATIONS))],
    db: Annotated[Session, Depends(get_db)],
    whatsapp: Annotated[WhatsAppGateway, Depends(get_whatsapp_gateway)],
) -> ApiResponse[MessageOut]:
    """Send a manual outbound reply as a human operator via WhatsApp."""
    msg = ConversationService(db, whatsapp=whatsapp).send_operator_message(
        conversation_id,
        text=body.text,
        operator=user,
        order_task_id=body.order_task_id,
    )
    return ok(MessageOut.model_validate(msg))
