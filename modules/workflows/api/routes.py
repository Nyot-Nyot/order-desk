"""Workflows REST endpoints (/api/v1/orders/{id}/timeline, /reply)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from apps.api.dependencies import get_ai_provider, require_permission
from modules.agent.application.ports import AIProvider
from modules.orders.api.routes import _to_order_response
from modules.users.domain.entities import AuthenticatedUser
from modules.workflows.api.schemas import (
    CustomerReplyRequest,
    CustomerReplyResponse,
    TimelineEntryResponse,
)
from modules.workflows.application.services import WorkflowService
from shared.config import Settings, get_settings
from shared.database.session import get_db
from shared.schemas.api import ApiResponse, ok
from shared.security.rbac import Permission

router = APIRouter(prefix="/orders", tags=["orders", "workflows"])


@router.get("/{order_id}/timeline", response_model=ApiResponse[list[TimelineEntryResponse]])
def get_order_timeline(
    order_id: str,
    _current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.VIEW_ORDERS))
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[list[TimelineEntryResponse]]:
    """Return chronological workflow events and audit entries for an order task."""
    entries = WorkflowService(db).get_timeline(order_id)
    return ok(
        [
            TimelineEntryResponse(
                entry_type=e.entry_type,
                title=e.title,
                actor_type=e.actor_type,
                from_state=e.from_state,
                to_state=e.to_state,
                details=e.details,
                occurred_at=e.occurred_at,
            )
            for e in entries
        ]
    )


@router.post("/{order_id}/reply", response_model=ApiResponse[CustomerReplyResponse])
def submit_customer_reply(
    order_id: str,
    payload: CustomerReplyRequest,
    _current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.EDIT_ORDER_DRAFT))
    ],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    ai_provider: Annotated[AIProvider, Depends(get_ai_provider)],
) -> ApiResponse[CustomerReplyResponse]:
    """Resume a waiting_for_customer workflow with an idempotent customer reply."""
    service = WorkflowService(
        db,
        ai_provider=ai_provider,
        inventory_max_age_minutes=settings.inventory_max_age_minutes,
    )
    res = service.handle_customer_reply(
        order_id,
        message=payload.message,
        idempotency_key=payload.idempotency_key,
    )
    return ok(
        CustomerReplyResponse(
            order_task=_to_order_response(res.task),
            deduplicated=res.deduplicated,
            clarification=res.clarification,
            reply_text=res.reply_text,
        )
    )
