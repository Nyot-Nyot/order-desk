"""Sales order creation, idempotency, policy gate, and timeout reconciliation service."""

from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from modules.approvals.application.services import ApprovalService
from modules.approvals.domain.enums import ApprovalStatus
from modules.audit.application.services import AuditService
from modules.audit.domain.enums import ActorType
from modules.customers.application.services import CustomerService
from modules.inventory.application.services import (
    InventoryService,
    StockReservationRequest,
)
from modules.inventory.domain.rules import InventoryCheckStatus
from modules.orders.application.ports import GatewayOrderPayload, SalesOrderGateway
from modules.orders.application.services import OrderDraftService
from modules.orders.domain.rules import ValidationStatus, WorkflowState
from modules.orders.infrastructure.gateway import InternalDatabaseSalesOrderGateway
from modules.orders.infrastructure.models import SalesOrderItemModel, SalesOrderModel
from modules.orders.infrastructure.repositories import SalesOrderRepository
from modules.quotations.domain.enums import ConfirmationDecision, QuotationStatus
from modules.quotations.infrastructure.repositories import QuotationRepository
from modules.tenants.infrastructure.models import TenantModel
from modules.workflows.application.services import WorkflowService
from modules.workflows.infrastructure.repositories import WorkflowRepository
from shared.exceptions.errors import (
    ConflictError,
    ExternalServiceError,
    NotFoundError,
    ValidationAppError,
)


class SalesOrderService:
    """Enforces FR-SO-01/02/03 preconditions, idempotency, and timeout reconciliation."""

    def __init__(
        self,
        db: Session,
        *,
        gateway: SalesOrderGateway | None = None,
        sales_orders: SalesOrderRepository | None = None,
        orders: OrderDraftService | None = None,
        quotations: QuotationRepository | None = None,
        approvals: ApprovalService | None = None,
        customers: CustomerService | None = None,
        audit: AuditService | None = None,
        workflows: WorkflowService | None = None,
        workflow_repo: WorkflowRepository | None = None,
        inventory: InventoryService | None = None,
        tenant: TenantModel | None = None,
    ) -> None:
        self._db = db
        self._tenant = tenant
        self._gateway = gateway or InternalDatabaseSalesOrderGateway()
        self._repo = sales_orders or SalesOrderRepository(db)
        self._customers = customers or CustomerService(db, tenant=tenant)
        self._orders = orders or OrderDraftService(db, customers=self._customers, tenant=tenant)
        self._quotations = quotations or QuotationRepository(db)
        self._audit = audit or AuditService(db)
        self._inventory = inventory or InventoryService(db)
        self._workflow_repo = workflow_repo or WorkflowRepository(db)
        self._workflows = workflows or WorkflowService(
            db,
            repo=self._workflow_repo,
            audit=self._audit,
            orders=self._orders,
        )
        self._approvals = approvals or ApprovalService(
            db,
            orders=self._orders,
            customers=self._customers,
            quotations=self._quotations,
            audit=self._audit,
            workflows=self._workflows,
        )

    def get_sales_order_for_task(self, order_identifier: str) -> SalesOrderModel:
        """Retrieve sales order associated with an order task."""
        task = self._orders.get_order(order_identifier)
        so = self._repo.get_by_order_task(task.id)
        if so is None:
            raise NotFoundError(
                code="SALES_ORDER_NOT_FOUND",
                message=f"No sales order exists for task '{task.task_number}'",
            )
        return so

    def create_sales_order(
        self,
        order_identifier: str,
        *,
        idempotency_key: str | None = None,
        max_auto_total: Decimal = Decimal("5000000.00"),
        actor_id: str | None = None,
    ) -> tuple[SalesOrderModel, bool]:
        """Create a sales order atomically after verifying all preconditions and idempotency."""
        task = self._orders.get_order(order_identifier)
        qt = self._quotations.get_latest_for_order(task.id)
        if qt is None:
            raise ValidationAppError(
                code="QUOTATION_REQUIRED",
                message="A confirmed quotation is required before creating a sales order",
            )

        effective_key = idempotency_key or f"create-sales-order:{task.id}:{qt.version}"

        # Idempotency & duplicate protection (FR-SO-02)
        existing_by_key = self._repo.get_by_idempotency_key(effective_key)
        if existing_by_key is not None:
            if existing_by_key.status == "uncertain":
                return self.reconcile_sales_order(str(existing_by_key.id), actor_id=actor_id), True
            return existing_by_key, True

        existing_for_task = self._repo.get_by_order_task(task.id)
        if existing_for_task is not None:
            if existing_for_task.status == "uncertain":
                return (
                    self.reconcile_sales_order(str(existing_for_task.id), actor_id=actor_id),
                    True,
                )
            return existing_for_task, True

        # Preconditions (FR-SO-01)
        if task.customer_id is None:
            raise ValidationAppError(
                code="CUSTOMER_UNIDENTIFIED",
                message="Customer must be identified before creating a sales order",
            )
        customer = self._customers.get_customer(str(task.customer_id))
        if task.draft is None or task.draft.validation_status != ValidationStatus.VALID.value:
            raise ValidationAppError(
                code="DRAFT_NOT_VALID",
                message="All draft items must be valid before creating a sales order",
            )
        if qt.status != QuotationStatus.CONFIRMED.value:
            raise ConflictError(
                code="CUSTOMER_CONFIRMATION_REQUIRED",
                message=f"Latest quotation '{qt.quotation_number}' is '{qt.status}', not confirmed",
            )

        confirmed_record = next(
            (
                c
                for c in reversed(qt.confirmations)
                if c.decision == ConfirmationDecision.CONFIRMED.value
            ),
            None,
        )
        if confirmed_record is None:
            raise ConflictError(
                code="CUSTOMER_CONFIRMATION_REQUIRED",
                message="No explicit customer confirmation record found for the active quotation",
            )

        # Evaluate bounded-autonomy policy and block if approvals are pending or rejected
        approvals = self._approvals.evaluate_order_policy(
            task.id,
            quotation_id=qt.id,
            max_auto_total=max_auto_total,
        )
        blocking = [
            a
            for a in approvals
            if a.status in (ApprovalStatus.PENDING.value, ApprovalStatus.REJECTED.value)
        ]
        if blocking:
            raise ConflictError(
                code="APPROVAL_REQUIRED",
                message="Order requires human approval before sales order creation",
                details=[
                    {"id": str(a.id), "type": a.approval_type, "status": a.status} for a in blocking
                ],
            )

        # Fail fast before any state transition when stock cannot cover the confirmed
        # quotation, so the order task keeps its current state for human follow-up.
        self._ensure_stock_available(quotation=qt)

        # Atomic transaction: transition -> gateway -> insert SO & items -> completed -> outbox
        order_number = f"ORD-{uuid4().hex[:8].upper()}"
        self._workflows.transition_task(
            task,
            to_state=WorkflowState.CREATING_SALES_ORDER,
            step="creating_sales_order",
            event_type="sales_order.creation_started",
            idempotency_key=f"so-start:{effective_key}",
            payload={"order_number": order_number},
            actor_type=ActorType.USER if actor_id else ActorType.SYSTEM,
            actor_id=actor_id,
        )

        payload = GatewayOrderPayload(
            order_number=order_number,
            idempotency_key=effective_key,
            customer_id=str(customer.id),
            currency=qt.currency,
            total_amount=Decimal(qt.total_amount),
            items=list(qt.items_snapshot),
        )

        try:
            # Reserve stock deterministically before dispatching to the gateway so that an
            # external ERP never receives an order OrderDesk cannot fulfil.
            self._inventory.reserve_stock(self._reservation_requests(quotation=qt))
            gateway_res = self._gateway.create_sales_order(payload)
        except (TimeoutError, ExternalServiceError) as exc:
            # Record uncertain state so reconciliation checks target system before retry (TDD 12.5)
            uncertain_so = self._build_sales_order_model(
                order_number=order_number,
                idempotency_key=effective_key,
                task_id=task.id,
                quotation=qt,
                confirmation_id=confirmed_record.id,
                customer_id=customer.id,
                status="uncertain",
                external_reference=order_number,
            )
            self._repo.create(uncertain_so)
            task.requires_attention = True
            task.attention_reason = f"Sales order creation uncertain: {exc}"
            self._audit.record(
                order_task_id=task.id,
                actor_type=ActorType.SYSTEM,
                action="sales_order.uncertain",
                entity_type="sales_order",
                entity_id=order_number,
                details={"error": str(exc)},
            )
            self._db.commit()
            raise ExternalServiceError(
                code="SALES_ORDER_UNCERTAIN",
                message="Sales order creation timed out; reconciliation required before retry",
                status_code=504,
            ) from exc
        except Exception as exc:
            # Deterministic failure: release the reservation and escalate for human review.
            self._db.rollback()
            task.requires_attention = True
            task.attention_reason = f"Sales order creation failed: {exc}"
            self._workflows.transition_task(
                task,
                to_state=WorkflowState.HUMAN_REQUIRED,
                step="sales_order_creation_failed",
                event_type="sales_order.creation_failed",
                idempotency_key=f"so-fail:{effective_key}",
                payload={"order_number": order_number},
                actor_type=ActorType.USER if actor_id else ActorType.SYSTEM,
                actor_id=actor_id,
            )
            raise

        so = self._build_sales_order_model(
            order_number=order_number,
            idempotency_key=effective_key,
            task_id=task.id,
            quotation=qt,
            confirmation_id=confirmed_record.id,
            customer_id=customer.id,
            status=gateway_res.status
            if gateway_res.status in ("created", "submitted")
            else "created",
            external_reference=gateway_res.external_reference,
        )
        self._repo.create(so)

        task.requires_attention = False
        task.attention_reason = None
        self._workflows.transition_task(
            task,
            to_state=WorkflowState.COMPLETED,
            step="completed",
            event_type="sales_order.created",
            idempotency_key=f"so-done:{effective_key}",
            payload={"order_number": order_number, "sales_order_id": str(so.id)},
            actor_type=ActorType.USER if actor_id else ActorType.SYSTEM,
            actor_id=actor_id,
            outbox_event_type="sales_order.created",
            outbox_payload={
                "sales_order_id": str(so.id),
                "order_number": order_number,
                "order_task_id": str(task.id),
            },
        )
        return self._repo.get_by_id(so.id) or so, False

    def reconcile_sales_order(
        self,
        sales_order_identifier: str,
        *,
        actor_id: str | None = None,
    ) -> SalesOrderModel:
        """Reconcile an uncertain sales order against the target gateway (TDD Section 12.5)."""
        so: SalesOrderModel | None = None
        try:
            so = self._repo.get_by_id(UUID(sales_order_identifier))
        except ValueError:
            so = self._repo.get_by_order_number(sales_order_identifier)
        if so is None:
            raise NotFoundError(
                code="SALES_ORDER_NOT_FOUND",
                message=f"Sales order '{sales_order_identifier}' was not found",
            )

        if so.status != "uncertain":
            return so

        task = self._orders.get_order(str(so.order_task_id))
        status_res = self._gateway.get_sales_order_status(so.external_reference or so.order_number)
        if status_res.status in ("created", "submitted"):
            so.status = status_res.status
            so.external_reference = status_res.external_reference or so.external_reference
            task.requires_attention = False
            task.attention_reason = None
            self._workflows.transition_task(
                task,
                to_state=WorkflowState.COMPLETED,
                step="reconciled_completed",
                event_type="sales_order.reconciled",
                idempotency_key=f"so-rec:{so.id}",
                payload={"order_number": so.order_number, "status": so.status},
                actor_type=ActorType.USER if actor_id else ActorType.SYSTEM,
                actor_id=actor_id,
                outbox_event_type="sales_order.created",
                outbox_payload={
                    "sales_order_id": str(so.id),
                    "order_number": so.order_number,
                    "order_task_id": str(task.id),
                },
            )
            return self._repo.get_by_id(so.id) or so

        if status_res.status == "not_found":
            # The external system has no record of the order, so the held reservation is
            # released and the task goes back to human review.
            quotation = self._quotations.get_by_id(so.quotation_id)
            if quotation is not None:
                self._inventory.release_stock_requests(
                    self._reservation_requests(quotation=quotation)
                )

        task.requires_attention = True
        task.attention_reason = "Sales order reconciliation inconclusive; manual review required"
        self._workflows.transition_task(
            task,
            to_state=WorkflowState.HUMAN_REQUIRED,
            step="reconciliation_failed",
            event_type="sales_order.reconciliation_inconclusive",
            idempotency_key=f"so-rec-fail:{so.id}:{uuid4().hex[:6]}",
            payload={"order_number": so.order_number, "gateway_status": status_res.status},
        )
        return self._repo.get_by_id(so.id) or so

    def _reservation_requests(self, *, quotation: object) -> list[StockReservationRequest]:
        """Build stock reservation requests from a confirmed quotation snapshot."""
        from modules.quotations.infrastructure.models import QuotationModel

        assert isinstance(quotation, QuotationModel)
        requests: list[StockReservationRequest] = []
        for snap in quotation.items_snapshot:
            raw_product_id = snap.get("product_id")
            if not raw_product_id:
                continue
            requests.append(
                StockReservationRequest(
                    product_id=UUID(str(raw_product_id)),
                    quantity=Decimal(str(snap["quantity"])),
                    unit=str(snap["unit"]),
                )
            )
        return requests

    def _ensure_stock_available(self, *, quotation: object) -> None:
        """Raise a conflict error when current stock cannot cover the confirmed quotation.

        The check runs before any workflow transition so a stock problem never leaves an
        order task stranded in `creating_sales_order`.
        """
        for request in self._reservation_requests(quotation=quotation):
            result = self._inventory.check_availability(
                product_id=request.product_id,
                requested_quantity=request.quantity,
                requested_unit=request.unit,
            )
            if result.is_available:
                continue
            details: dict[str, object] = {
                "product_id": str(request.product_id),
                "requested_quantity": str(result.requested_quantity),
                "sellable_quantity": (
                    str(result.sellable_quantity) if result.sellable_quantity is not None else None
                ),
                "unit": result.unit,
            }
            if result.status == InventoryCheckStatus.INSUFFICIENT:
                raise ConflictError(
                    code="INSUFFICIENT_STOCK",
                    message=result.reason or "Insufficient stock for the confirmed quotation",
                    details=details,
                )
            raise ConflictError(
                code="INVENTORY_UNAVAILABLE",
                message=result.reason or "Inventory snapshot is unavailable for reservation",
                details=details,
            )

    def _build_sales_order_model(
        self,
        *,
        order_number: str,
        idempotency_key: str,
        task_id: UUID,
        quotation: object,
        confirmation_id: UUID,
        customer_id: UUID,
        status: str,
        external_reference: str | None,
    ) -> SalesOrderModel:
        from modules.quotations.infrastructure.models import QuotationModel

        assert isinstance(quotation, QuotationModel)
        so = SalesOrderModel(
            tenant_id=quotation.tenant_id,
            order_number=order_number,
            idempotency_key=idempotency_key,
            order_task_id=task_id,
            quotation_id=quotation.id,
            confirmation_id=confirmation_id,
            customer_id=customer_id,
            currency=quotation.currency,
            subtotal_amount=quotation.subtotal_amount,
            discount_amount=quotation.discount_amount,
            tax_amount=quotation.tax_amount,
            total_amount=quotation.total_amount,
            delivery_address=quotation.delivery_address,
            status=status,
            external_reference=external_reference,
        )
        for snap in quotation.items_snapshot:
            price_src = snap.get("price_source_id")
            so.items.append(
                SalesOrderItemModel(
                    product_id=UUID(str(snap["product_id"])),
                    sku=str(snap["sku"]),
                    product_name=str(snap["product_name"]),
                    quantity=Decimal(str(snap["quantity"])),
                    unit=str(snap["unit"]),
                    unit_price=Decimal(str(snap["unit_price"])),
                    discount_amount=Decimal(str(snap.get("discount_amount", "0.00"))),
                    subtotal_amount=Decimal(str(snap["subtotal_amount"])),
                    price_source_id=UUID(str(price_src)) if price_src else None,
                )
            )
        return so
