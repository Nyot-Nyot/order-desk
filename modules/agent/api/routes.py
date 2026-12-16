"""AI interpretation REST endpoints (/api/v1/orders/interpret)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from apps.api.dependencies import get_ai_provider, require_permission
from modules.agent.api.schemas import InterpretOrderRequest, InterpretOrderResponse
from modules.agent.application.ports import AIProvider
from modules.agent.application.services import OrderInterpretationService
from modules.orders.api.routes import _to_order_response
from modules.users.domain.entities import AuthenticatedUser
from shared.config import Settings, get_settings
from shared.database.session import get_db
from shared.schemas.api import ApiResponse, ok
from shared.security.rbac import Permission

router = APIRouter(prefix="/orders", tags=["orders", "agent"])


@router.post("/interpret", response_model=ApiResponse[InterpretOrderResponse])
def interpret_order_message(
    payload: InterpretOrderRequest,
    current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.EDIT_ORDER_DRAFT))
    ],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    ai_provider: Annotated[AIProvider, Depends(get_ai_provider)],
) -> ApiResponse[InterpretOrderResponse]:
    """Interpret an unstructured customer message into a deterministically validated draft."""
    service = OrderInterpretationService(
        db,
        ai_provider=ai_provider,
        inventory_max_age_minutes=settings.inventory_max_age_minutes,
    )
    result = service.interpret_message(
        message=payload.message,
        customer_identifier=payload.customer_identifier,
        whatsapp_number=payload.whatsapp_number,
        delivery_address=payload.delivery_address,
        created_by_user_id=current_user.id,
    )
    return ok(
        InterpretOrderResponse(
            intent=result.intent,
            extracted=result.extracted,
            order_task=_to_order_response(result.order_task) if result.order_task else None,
            clarification=result.clarification,
            reply_text=result.reply_text,
        )
    )
