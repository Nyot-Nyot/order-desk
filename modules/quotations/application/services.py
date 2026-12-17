"""Quotations and customer confirmation application service."""

from datetime import datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from modules.audit.application.services import AuditService
from modules.audit.domain.enums import ActorType
from modules.orders.application.services import OrderDraftService
from modules.orders.domain.rules import ValidationStatus, WorkflowState
from modules.pricing.domain.rules import ensure_utc
from modules.products.application.services import ProductService
from modules.quotations.domain.enums import ConfirmationDecision, QuotationStatus
from modules.quotations.infrastructure.models import CustomerConfirmationModel, QuotationModel
from modules.quotations.infrastructure.repositories import QuotationRepository
from modules.tenants.infrastructure.models import TenantModel
from modules.workflows.application.services import WorkflowService
from modules.workflows.infrastructure.models import OutboxEventModel
from modules.workflows.infrastructure.repositories import WorkflowRepository
from shared.database.base import utc_now
from shared.exceptions.errors import ConflictError, NotFoundError, ValidationAppError


class QuotationService:
    """Manages versioned quotations and explicit customer confirmations."""

    def __init__(
        self,
        db: Session,
        *,
        repo: QuotationRepository | None = None,
        orders: OrderDraftService | None = None,
        products: ProductService | None = None,
        audit: AuditService | None = None,
        workflows: WorkflowService | None = None,
        workflow_repo: WorkflowRepository | None = None,
        tenant: TenantModel | None = None,
    ) -> None:
        self._db = db
        self._tenant = tenant
        self._repo = repo or QuotationRepository(db, tenant=tenant)
        self._orders = orders or OrderDraftService(db, tenant=tenant)
        self._products = products or ProductService(db, tenant=tenant)
        self._audit = audit or AuditService(db)
        self._workflow_repo = workflow_repo or WorkflowRepository(db)
        self._workflows = workflows or WorkflowService(
            db,
            repo=self._workflow_repo,
            audit=self._audit,
            orders=self._orders,
        )

    def get_quotation(self, identifier: str) -> QuotationModel:
        """Retrieve quotation by UUID or quotation_number."""
        qt: QuotationModel | None = None
        try:
            qt = self._repo.get_by_id(UUID(identifier))
        except ValueError:
            qt = self._repo.get_by_number(identifier)
        if qt is None:
            raise NotFoundError(
                code="QUOTATION_NOT_FOUND",
                message=f"Quotation '{identifier}' was not found",
            )
        return qt

    def list_quotations_for_order(self, order_identifier: str) -> list[QuotationModel]:
        """List all quotation versions for an order task."""
        task = self._orders.get_order(order_identifier)
        return self._repo.list_for_order(task.id)

    def generate_quotation(
        self,
        order_identifier: str,
        *,
        valid_hours: int = 48,
        actor_id: str | None = None,
        as_of: datetime | None = None,
    ) -> QuotationModel:
        """Generate a new quotation version from a fully validated draft."""
        task = self._orders.get_order(order_identifier)
        if task.draft is None:
            raise NotFoundError(code="DRAFT_NOT_FOUND", message="Order draft not found")
        if task.customer_id is None:
            raise ValidationAppError(
                code="CUSTOMER_UNIDENTIFIED",
                message="Cannot generate quotation without an identified customer",
            )
        if task.draft.validation_status != ValidationStatus.VALID.value:
            raise ValidationAppError(
                code="DRAFT_NOT_VALID",
                message="Quotation requires all order items to pass deterministic validation",
            )

        now = ensure_utc(as_of or utc_now())
        self._repo.supersede_previous(task.id)
        next_version = self._repo.get_max_version(task.id) + 1
        qt_number = f"QT-{task.task_number}-V{next_version}"

        snapshot: list[dict[str, object]] = []
        for item in task.draft.items:
            if item.product_id is None:
                continue
            product = self._products.get_product(str(item.product_id))
            snapshot.append(
                {
                    "line_number": item.line_number,
                    "product_id": str(item.product_id),
                    "sku": product.sku,
                    "product_name": product.name,
                    "quantity": str(item.normalized_quantity or item.requested_quantity),
                    "unit": item.normalized_unit or item.requested_unit,
                    "unit_price": str(item.unit_price or "0.00"),
                    "discount_amount": str(item.discount_amount),
                    "subtotal_amount": str(item.subtotal_amount),
                    "price_source_id": str(item.price_source_id) if item.price_source_id else None,
                }
            )

        qt = self._repo.create(
            QuotationModel(
                tenant_id=task.tenant_id,
                order_task_id=task.id,
                order_draft_id=task.draft.id,
                quotation_number=qt_number,
                version=next_version,
                customer_id=task.customer_id,
                currency=task.draft.currency,
                subtotal_amount=task.draft.subtotal_amount,
                discount_amount=task.draft.discount_amount,
                tax_amount=task.draft.tax_amount,
                total_amount=task.draft.total_amount,
                delivery_address=task.draft.delivery_address,
                items_snapshot=snapshot,
                status=QuotationStatus.DRAFT.value,
                valid_until=now + timedelta(hours=valid_hours),
            )
        )

        self._audit.record(
            order_task_id=task.id,
            actor_type=ActorType.USER if actor_id else ActorType.SYSTEM,
            actor_id=actor_id,
            action="quotation.generated",
            entity_type="quotation",
            entity_id=qt_number,
            details={"version": next_version, "total_amount": str(qt.total_amount)},
        )

        if task.workflow_state != WorkflowState.QUOTATION_READY.value:
            self._workflows.transition_task(
                task,
                to_state=WorkflowState.QUOTATION_READY,
                step="quotation_generated",
                event_type="quotation.generated",
                idempotency_key=f"qt-gen:{task.id}:v{next_version}",
                payload={"quotation_number": qt_number, "version": next_version},
            )
        else:
            self._db.commit()

        return self.get_quotation(str(qt.id))

    def send_quotation(
        self,
        quotation_identifier: str,
        *,
        actor_id: str | None = None,
        as_of: datetime | None = None,
    ) -> QuotationModel:
        """Mark quotation as sent and enqueue WhatsApp delivery via transactional outbox."""
        qt = self.get_quotation(quotation_identifier)
        if qt.status in (
            QuotationStatus.SUPERSEDED.value,
            QuotationStatus.REJECTED.value,
            QuotationStatus.EXPIRED.value,
        ):
            raise ConflictError(
                code="QUOTATION_NOT_SENDABLE",
                message=f"Quotation '{qt.quotation_number}' in status '{qt.status}' cannot be sent",
            )

        now = ensure_utc(as_of or utc_now())
        qt.status = QuotationStatus.SENT.value
        qt.sent_at = now

        task = self._orders.get_order(str(qt.order_task_id))
        self._workflow_repo.enqueue_outbox(
            OutboxEventModel(
                order_task_id=task.id,
                event_type="quotation.send_requested",
                payload={
                    "quotation_id": str(qt.id),
                    "quotation_number": qt.quotation_number,
                    "version": qt.version,
                },
            )
        )
        self._workflows.transition_task(
            task,
            to_state=WorkflowState.WAITING_FOR_CUSTOMER,
            step="awaiting_confirmation",
            event_type="quotation.sent",
            idempotency_key=f"qt-send:{qt.id}:{uuid4().hex[:8]}",
            payload={"quotation_number": qt.quotation_number, "version": qt.version},
            actor_type=ActorType.USER if actor_id else ActorType.SYSTEM,
            actor_id=actor_id,
            expires_at=qt.valid_until,
        )
        return self.get_quotation(str(qt.id))

    def record_confirmation(
        self,
        quotation_identifier: str,
        *,
        decision: ConfirmationDecision,
        idempotency_key: str,
        raw_response: str | None = None,
        source_message_id: str | None = None,
        as_of: datetime | None = None,
    ) -> tuple[QuotationModel, CustomerConfirmationModel, bool]:
        """Record explicit customer decision against a specific quotation version."""
        qt = self.get_quotation(quotation_identifier)
        existing = self._repo.get_confirmation_by_key(idempotency_key)
        if existing is not None:
            return qt, existing, True

        if qt.status in (
            QuotationStatus.SUPERSEDED.value,
            QuotationStatus.REJECTED.value,
            QuotationStatus.EXPIRED.value,
        ):
            raise ConflictError(
                code="QUOTATION_INACTIVE",
                message=f"Quotation '{qt.quotation_number}' is '{qt.status}' and cannot be used",
            )

        now = ensure_utc(as_of or utc_now())
        if qt.valid_until is not None and ensure_utc(qt.valid_until) < now:
            qt.status = QuotationStatus.EXPIRED.value
            self._db.commit()
            raise ConflictError(
                code="QUOTATION_EXPIRED",
                message=f"Quotation '{qt.quotation_number}' has expired",
            )

        confirmation = self._repo.add_confirmation(
            CustomerConfirmationModel(
                quotation_id=qt.id,
                order_task_id=qt.order_task_id,
                decision=decision.value,
                source_message_id=source_message_id,
                raw_response=raw_response,
                idempotency_key=idempotency_key,
                confirmed_at=now,
            )
        )

        task = self._orders.get_order(str(qt.order_task_id))
        self._audit.record(
            order_task_id=task.id,
            actor_type=ActorType.CUSTOMER,
            action=f"quotation.{decision.value}",
            entity_type="quotation",
            entity_id=qt.quotation_number,
            details={"version": qt.version, "raw_response": raw_response},
        )

        if decision == ConfirmationDecision.CONFIRMED:
            qt.status = QuotationStatus.CONFIRMED.value
            self._db.commit()
        elif decision == ConfirmationDecision.REJECTED:
            qt.status = QuotationStatus.REJECTED.value
            self._workflows.transition_task(
                task,
                to_state=WorkflowState.CANCELLED,
                step="quotation_rejected",
                event_type="quotation.rejected",
                idempotency_key=f"qt-rej:{confirmation.id}",
                payload={"quotation_number": qt.quotation_number},
                actor_type=ActorType.CUSTOMER,
            )
        else:
            # Ambiguous or change_requested never confirms a sales order (FR-QUO-03)
            self._db.commit()

        return self.get_quotation(str(qt.id)), confirmation, False
