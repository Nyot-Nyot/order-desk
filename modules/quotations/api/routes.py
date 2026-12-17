"""Quotations REST endpoints (/api/v1/quotations/* and /api/v1/orders/{id}/quotation)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from apps.api.dependencies import require_permission
from modules.quotations.api.schemas import (
    ConfirmQuotationRequest,
    ConfirmQuotationResponse,
    CustomerConfirmationResponse,
    QuotationResponse,
)
from modules.quotations.application.services import QuotationService
from modules.quotations.infrastructure.models import CustomerConfirmationModel, QuotationModel
from modules.tenants.application.services import resolve_tenant_for_user
from modules.users.domain.entities import AuthenticatedUser
from shared.config import Settings, get_settings
from shared.database.session import get_db
from shared.schemas.api import ApiResponse, ok
from shared.security.rbac import Permission

router = APIRouter(tags=["quotations"])


def _to_confirmation_response(model: CustomerConfirmationModel) -> CustomerConfirmationResponse:
    return CustomerConfirmationResponse(
        id=model.id,
        quotation_id=model.quotation_id,
        decision=model.decision,
        raw_response=model.raw_response,
        source_message_id=model.source_message_id,
        confirmed_at=model.confirmed_at,
    )


def _to_quotation_response(model: QuotationModel) -> QuotationResponse:
    return QuotationResponse(
        id=model.id,
        order_task_id=model.order_task_id,
        order_draft_id=model.order_draft_id,
        quotation_number=model.quotation_number,
        version=model.version,
        customer_id=model.customer_id,
        currency=model.currency,
        subtotal_amount=model.subtotal_amount,
        discount_amount=model.discount_amount,
        tax_amount=model.tax_amount,
        total_amount=model.total_amount,
        delivery_address=model.delivery_address,
        items_snapshot=model.items_snapshot,
        status=model.status,
        valid_until=model.valid_until,
        sent_at=model.sent_at,
        created_at=model.created_at,
        confirmations=[_to_confirmation_response(c) for c in model.confirmations],
    )


@router.get("/orders/{order_id}/quotations", response_model=ApiResponse[list[QuotationResponse]])
def list_order_quotations(
    order_id: str,
    _current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.VIEW_ORDERS))
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[list[QuotationResponse]]:
    """List all quotation versions generated for an order task."""
    items = QuotationService(
        db, tenant=resolve_tenant_for_user(db, _current_user.id)
    ).list_quotations_for_order(order_id)
    return ok([_to_quotation_response(qt) for qt in items])


@router.get("/quotations/{quotation_id}", response_model=ApiResponse[QuotationResponse])
def get_quotation(
    quotation_id: str,
    _current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.VIEW_ORDERS))
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[QuotationResponse]:
    """Fetch quotation details by UUID or quotation_number."""
    qt = QuotationService(db, tenant=resolve_tenant_for_user(db, _current_user.id)).get_quotation(
        quotation_id
    )
    return ok(_to_quotation_response(qt))


@router.post("/orders/{order_id}/quotation", response_model=ApiResponse[QuotationResponse])
def generate_quotation(
    order_id: str,
    current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.EDIT_ORDER_DRAFT))
    ],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ApiResponse[QuotationResponse]:
    """Generate a new versioned quotation from a validated order draft."""
    qt = QuotationService(
        db, tenant=resolve_tenant_for_user(db, current_user.id)
    ).generate_quotation(
        order_id,
        valid_hours=settings.quotation_validity_hours,
        actor_id=str(current_user.id),
    )
    return ok(_to_quotation_response(qt))


@router.post("/quotations/{quotation_id}/send", response_model=ApiResponse[QuotationResponse])
def send_quotation(
    quotation_id: str,
    current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.EDIT_ORDER_DRAFT))
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[QuotationResponse]:
    """Send quotation to customer via transactional outbox."""
    qt = QuotationService(db, tenant=resolve_tenant_for_user(db, current_user.id)).send_quotation(
        quotation_id,
        actor_id=str(current_user.id),
    )
    return ok(_to_quotation_response(qt))


@router.post(
    "/quotations/{quotation_id}/confirm",
    response_model=ApiResponse[ConfirmQuotationResponse],
)
def confirm_quotation(
    quotation_id: str,
    payload: ConfirmQuotationRequest,
    _current_user: Annotated[
        AuthenticatedUser, Depends(require_permission(Permission.EDIT_ORDER_DRAFT))
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[ConfirmQuotationResponse]:
    """Record explicit customer decision for a quotation version."""
    qt, conf, dedup = QuotationService(
        db, tenant=resolve_tenant_for_user(db, _current_user.id)
    ).record_confirmation(
        quotation_id,
        decision=payload.decision,
        idempotency_key=payload.idempotency_key,
        raw_response=payload.raw_response,
        source_message_id=payload.source_message_id,
    )
    return ok(
        ConfirmQuotationResponse(
            quotation=_to_quotation_response(qt),
            confirmation=_to_confirmation_response(conf),
            deduplicated=dedup,
        )
    )
