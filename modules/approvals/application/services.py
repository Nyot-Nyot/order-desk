"""Approval policy evaluation and RBAC-enforced decision service."""

from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from modules.approvals.domain.enums import ApprovalStatus, ApprovalType
from modules.approvals.infrastructure.models import ApprovalModel
from modules.approvals.infrastructure.repositories import ApprovalRepository
from modules.audit.application.services import AuditService
from modules.audit.domain.enums import ActorType
from modules.customers.application.services import CustomerService
from modules.orders.application.services import OrderDraftService
from modules.orders.domain.rules import WorkflowState
from modules.quotations.infrastructure.repositories import QuotationRepository
from modules.tenants.infrastructure.models import TenantModel
from modules.users.domain.entities import AuthenticatedUser
from modules.workflows.application.services import WorkflowService
from shared.database.base import utc_now
from shared.exceptions.errors import AuthorizationError, ConflictError, NotFoundError
from shared.security.rbac import Permission, has_permission


class ApprovalService:
    """Evaluates autonomy boundaries and enforces backend human approval decisions."""

    def __init__(
        self,
        db: Session,
        *,
        repo: ApprovalRepository | None = None,
        orders: OrderDraftService | None = None,
        customers: CustomerService | None = None,
        quotations: QuotationRepository | None = None,
        audit: AuditService | None = None,
        workflows: WorkflowService | None = None,
        tenant: TenantModel | None = None,
    ) -> None:
        self._db = db
        self._tenant = tenant
        self._repo = repo or ApprovalRepository(db, tenant=tenant)
        self._customers = customers or CustomerService(db, tenant=tenant)
        self._orders = orders or OrderDraftService(db, customers=self._customers, tenant=tenant)
        self._quotations = quotations or QuotationRepository(db)
        self._audit = audit or AuditService(db)
        self._workflows = workflows or WorkflowService(db, audit=self._audit, orders=self._orders)

    def list_approvals(
        self,
        *,
        status: str | None = None,
        order_task_id: UUID | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[ApprovalModel], int]:
        """List approval requests for the approval queue."""
        return self._repo.list_approvals(
            status=status,
            order_task_id=order_task_id,
            limit=limit,
            offset=offset,
        )

    def get_approval(self, approval_id: UUID) -> ApprovalModel:
        """Fetch an approval request by UUID."""
        rec = self._repo.get_by_id(approval_id)
        if rec is None:
            raise NotFoundError(
                code="APPROVAL_NOT_FOUND",
                message=f"Approval '{approval_id}' was not found",
            )
        return rec

    def evaluate_order_policy(
        self,
        order_task_id: UUID,
        *,
        quotation_id: UUID,
        max_auto_total: Decimal = Decimal("5000000.00"),
    ) -> list[ApprovalModel]:
        """Evaluate bounded-autonomy rules and create pending approvals if needed."""
        task = self._orders.get_order(str(order_task_id))
        qt = self._quotations.get_by_id(quotation_id)
        if qt is None:
            raise NotFoundError(code="QUOTATION_NOT_FOUND", message="Quotation not found")

        # Invalidate any approvals tied to superseded quotation versions (FR-APR-02)
        self._repo.invalidate_outdated(order_task_id=task.id, current_quotation_id=qt.id)
        existing = [
            item
            for item in self._repo.list_for_order(task.id)
            if item.quotation_id == qt.id and item.status != ApprovalStatus.INVALIDATED.value
        ]
        existing_types = {item.approval_type for item in existing}
        created: list[ApprovalModel] = []

        if Decimal(qt.total_amount) > max_auto_total and (
            ApprovalType.TRANSACTION_LIMIT_EXCEEDED.value not in existing_types
        ):
            created.append(
                self._repo.create(
                    ApprovalModel(
                        tenant_id=task.tenant_id,
                        order_task_id=task.id,
                        quotation_id=qt.id,
                        approval_type=ApprovalType.TRANSACTION_LIMIT_EXCEEDED.value,
                        reason=(f"Order total {qt.total_amount} exceeds limit {max_auto_total}"),
                        policy_rule=f"max_auto_order_total <= {max_auto_total}",
                        requested_action="create_sales_order",
                        context_snapshot={
                            "quotation_number": qt.quotation_number,
                            "total_amount": str(qt.total_amount),
                            "limit": str(max_auto_total),
                        },
                    )
                )
            )

        if task.customer_id is not None:
            customer = self._customers.get_customer(str(task.customer_id))
            if (customer.status != "active" or customer.whatsapp_conflict) and (
                ApprovalType.UNVERIFIED_CUSTOMER.value not in existing_types
            ):
                created.append(
                    self._repo.create(
                        ApprovalModel(
                            tenant_id=task.tenant_id,
                            order_task_id=task.id,
                            quotation_id=qt.id,
                            approval_type=ApprovalType.UNVERIFIED_CUSTOMER.value,
                            reason=f"Customer '{customer.name}' requires verification",
                            policy_rule="customer_must_be_active_without_conflict",
                            requested_action="create_sales_order",
                            context_snapshot={
                                "customer_code": customer.customer_code,
                                "customer_status": customer.status,
                                "whatsapp_conflict": customer.whatsapp_conflict,
                            },
                        )
                    )
                )

        if created:
            task.requires_attention = True
            task.attention_reason = "; ".join(c.reason for c in created)
            for item in created:
                self._audit.record(
                    order_task_id=task.id,
                    actor_type=ActorType.SYSTEM,
                    action="approval.requested",
                    entity_type="approval",
                    entity_id=str(item.id),
                    details={"approval_type": item.approval_type, "reason": item.reason},
                )
            if task.workflow_state != WorkflowState.WAITING_FOR_APPROVAL.value:
                self._workflows.transition_task(
                    task,
                    to_state=WorkflowState.WAITING_FOR_APPROVAL,
                    step="awaiting_approval",
                    event_type="approval.requested",
                    idempotency_key=f"apr-req:{task.id}:{qt.id}:{uuid4().hex[:6]}",
                    payload={"count": len(created)},
                )
            else:
                self._db.commit()
        else:
            self._db.commit()

        return [
            item
            for item in self._repo.list_for_order(task.id)
            if item.quotation_id == qt.id and item.status != ApprovalStatus.INVALIDATED.value
        ]

    def approve(
        self,
        approval_id: UUID,
        *,
        actor: AuthenticatedUser,
        note: str | None = None,
    ) -> ApprovalModel:
        """Approve a pending restricted action with backend RBAC enforcement."""
        if not has_permission(actor.role, Permission.APPROVE_RESTRICTED_ACTIONS):
            raise AuthorizationError(
                message=f"Role '{actor.role.value}' cannot approve restricted actions"
            )

        rec = self.get_approval(approval_id)
        if rec.status != ApprovalStatus.PENDING.value:
            raise ConflictError(
                code="APPROVAL_NOT_PENDING",
                message=f"Approval '{rec.id}' is already '{rec.status}'",
            )

        rec.status = ApprovalStatus.APPROVED.value
        rec.decided_by_user_id = actor.id
        rec.decision_note = note
        rec.decided_at = utc_now()

        task = self._orders.get_order(str(rec.order_task_id))
        self._audit.record(
            order_task_id=task.id,
            actor_type=ActorType.USER,
            actor_id=str(actor.id),
            action="approval.approved",
            entity_type="approval",
            entity_id=str(rec.id),
            details={"approval_type": rec.approval_type, "note": note},
        )

        remaining_pending = [
            item
            for item in self._repo.list_for_order(task.id)
            if item.id != rec.id and item.status == ApprovalStatus.PENDING.value
        ]
        if (
            not remaining_pending
            and task.workflow_state == WorkflowState.WAITING_FOR_APPROVAL.value
        ):
            task.requires_attention = False
            task.attention_reason = None
            self._workflows.transition_task(
                task,
                to_state=WorkflowState.QUOTATION_READY,
                step="approval_granted",
                event_type="approval.granted",
                idempotency_key=f"apr-ok:{rec.id}",
                payload={"approval_id": str(rec.id)},
                actor_type=ActorType.USER,
                actor_id=str(actor.id),
            )
        else:
            self._db.commit()

        return self.get_approval(rec.id)

    def reject(
        self,
        approval_id: UUID,
        *,
        actor: AuthenticatedUser,
        note: str | None = None,
    ) -> ApprovalModel:
        """Reject a pending approval and move workflow to human_required."""
        if not has_permission(actor.role, Permission.APPROVE_RESTRICTED_ACTIONS):
            raise AuthorizationError(
                message=f"Role '{actor.role.value}' cannot reject restricted actions"
            )

        rec = self.get_approval(approval_id)
        if rec.status != ApprovalStatus.PENDING.value:
            raise ConflictError(
                code="APPROVAL_NOT_PENDING",
                message=f"Approval '{rec.id}' is already '{rec.status}'",
            )

        rec.status = ApprovalStatus.REJECTED.value
        rec.decided_by_user_id = actor.id
        rec.decision_note = note
        rec.decided_at = utc_now()

        task = self._orders.get_order(str(rec.order_task_id))
        task.requires_attention = True
        task.attention_reason = note or f"Approval rejected: {rec.reason}"
        self._audit.record(
            order_task_id=task.id,
            actor_type=ActorType.USER,
            actor_id=str(actor.id),
            action="approval.rejected",
            entity_type="approval",
            entity_id=str(rec.id),
            details={"approval_type": rec.approval_type, "note": note},
        )
        self._workflows.transition_task(
            task,
            to_state=WorkflowState.HUMAN_REQUIRED,
            step="approval_rejected",
            event_type="approval.rejected",
            idempotency_key=f"apr-rej:{rec.id}",
            payload={"approval_id": str(rec.id), "note": note},
            actor_type=ActorType.USER,
            actor_id=str(actor.id),
        )
        return self.get_approval(rec.id)
