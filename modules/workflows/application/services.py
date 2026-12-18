"""Durable Workflow Engine service (state machine, resumption, retries, outbox, timeout)."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from uuid import uuid4

from sqlalchemy.orm import Session

from modules.agent.application.ports import AIProvider
from modules.agent.domain.schemas import (
    AgentContext,
    ClarificationMessageOutput,
    MessageIntent,
)
from modules.audit.application.services import AuditService
from modules.audit.domain.enums import ActorType
from modules.customers.application.services import CustomerService
from modules.messaging.domain.customer_formatter import (
    format_customer_clarification_issues,
    format_resume_review_message,
)
from modules.orders.application.services import OrderDraftService, OrderItemInput
from modules.orders.domain.rules import ValidationStatus, WorkflowState
from modules.orders.infrastructure.models import OrderTaskModel
from modules.pricing.domain.rules import ensure_utc
from modules.workflows.domain.retry import (
    ErrorClassification,
    classify_error,
    compute_backoff_seconds,
)
from modules.workflows.domain.state_machine import validate_transition
from modules.workflows.infrastructure.models import (
    OutboxEventModel,
    ToolExecutionModel,
    WorkflowEventModel,
)
from modules.workflows.infrastructure.repositories import WorkflowRepository
from shared.database.base import utc_now
from shared.exceptions.errors import ConflictError, NotFoundError

DEFAULT_CLARIFICATION_TIMEOUT_HOURS = 24
DEFAULT_MAX_RETRIES = 3


@dataclass(frozen=True, slots=True)
class WorkflowResumeResult:
    """Outcome of resuming a workflow from a customer reply or event."""

    task: OrderTaskModel
    deduplicated: bool
    clarification: ClarificationMessageOutput | None
    reply_text: str | None


@dataclass(frozen=True, slots=True)
class TimelineEntry:
    """Normalized timeline entry combining workflow events and audit logs."""

    entry_type: str
    title: str
    actor_type: str
    from_state: str | None
    to_state: str | None
    details: dict[str, object]
    occurred_at: datetime


class WorkflowService:
    """Controls durable workflow execution, resumption, retries, timeouts, and outbox."""

    def __init__(
        self,
        db: Session,
        *,
        ai_provider: AIProvider | None = None,
        repo: WorkflowRepository | None = None,
        audit: AuditService | None = None,
        orders: OrderDraftService | None = None,
        customers: CustomerService | None = None,
        inventory_max_age_minutes: int = 1440,
    ) -> None:
        self._db = db
        self._ai = ai_provider
        self._repo = repo or WorkflowRepository(db)
        self._audit = audit or AuditService(db)
        self._customers = customers or CustomerService(db)
        self._orders = orders or OrderDraftService(
            db,
            customers=self._customers,
            inventory_max_age_minutes=inventory_max_age_minutes,
        )

    def transition_task(
        self,
        task: OrderTaskModel,
        *,
        to_state: WorkflowState,
        step: str,
        event_type: str,
        idempotency_key: str,
        payload: dict[str, object] | None = None,
        actor_type: ActorType = ActorType.SYSTEM,
        actor_id: str | None = None,
        expires_at: datetime | None = None,
        outbox_event_type: str | None = None,
        outbox_payload: dict[str, object] | None = None,
    ) -> tuple[OrderTaskModel, bool]:
        """Transition workflow state atomically with idempotency, audit log, and optional outbox."""
        existing = self._repo.get_event_by_idempotency_key(idempotency_key)
        if existing is not None:
            return task, True

        from_state = WorkflowState(task.workflow_state)
        validate_transition(from_state, to_state)

        event = WorkflowEventModel(
            order_task_id=task.id,
            event_type=event_type,
            idempotency_key=idempotency_key,
            from_state=from_state.value,
            to_state=to_state.value,
            payload=payload or {},
            status="processed",
        )
        self._repo.add_event(event)

        task.workflow_state = to_state.value
        task.current_step = step
        task.last_processed_event_id = event.id
        task.expires_at = ensure_utc(expires_at) if expires_at is not None else None

        self._audit.record(
            order_task_id=task.id,
            actor_type=actor_type,
            actor_id=actor_id,
            action=event_type,
            entity_type="order_task",
            entity_id=task.task_number,
            details={
                "from_state": from_state.value,
                "to_state": to_state.value,
                "step": step,
                **(payload or {}),
            },
        )

        if outbox_event_type:
            self._repo.enqueue_outbox(
                OutboxEventModel(
                    order_task_id=task.id,
                    event_type=outbox_event_type,
                    payload=outbox_payload or {"order_task_id": str(task.id)},
                )
            )

        self._db.commit()
        return self._orders.get_order(str(task.id)), False

    def set_clarification_deadline(
        self,
        order_identifier: str,
        *,
        hours: int = DEFAULT_CLARIFICATION_TIMEOUT_HOURS,
        as_of: datetime | None = None,
    ) -> OrderTaskModel:
        """Persist explicit expiration timestamp for a waiting_for_customer workflow."""
        task = self._orders.get_order(order_identifier)
        base_time = ensure_utc(as_of or utc_now())
        task.expires_at = base_time + timedelta(hours=hours)
        self._db.commit()
        return self._orders.get_order(str(task.id))

    def handle_customer_reply(
        self,
        order_identifier: str,
        *,
        message: str,
        idempotency_key: str,
        as_of: datetime | None = None,
    ) -> WorkflowResumeResult:
        """Resume a waiting_for_customer workflow from a persisted DB state after reply."""
        task = self._orders.get_order(order_identifier)
        existing = self._repo.get_event_by_idempotency_key(idempotency_key)
        if existing is not None:
            return WorkflowResumeResult(
                task=task,
                deduplicated=True,
                clarification=None,
                reply_text=None,
            )

        if task.workflow_state not in (
            WorkflowState.WAITING_FOR_CUSTOMER.value,
            WorkflowState.HUMAN_REQUIRED.value,
        ):
            raise ConflictError(
                code="WORKFLOW_NOT_RESUMABLE",
                message=(
                    f"Workflow in state '{task.workflow_state}' cannot process a customer reply"
                ),
            )
        if self._ai is None:
            raise RuntimeError("AIProvider is required to interpret customer replies")
        if task.draft is None:
            raise NotFoundError(code="DRAFT_NOT_FOUND", message="Order draft not found")

        now = ensure_utc(as_of or utc_now())
        customer_name = None
        customer_code = None
        if task.customer_id:
            customer = self._customers.get_customer(str(task.customer_id))
            customer_name = customer.name
            customer_code = customer.customer_code

        raw_issues = (task.draft.validation_summary or {}).get("issues")
        pending_issues = [str(i) for i in raw_issues] if isinstance(raw_issues, list) else []

        ctx = AgentContext(
            customer_name=customer_name,
            customer_code=customer_code,
            current_workflow_state=task.workflow_state,
            pending_clarifications=pending_issues,
            draft_items_summary=[
                {
                    "name": it.requested_name,
                    "qty": str(it.requested_quantity),
                    "unit": it.requested_unit,
                    "status": it.validation_status,
                }
                for it in task.draft.items
            ],
        )

        extracted = self._ai.extract_order(message=message, context=ctx)
        self._repo.add_tool_execution(
            ToolExecutionModel(
                order_task_id=task.id,
                tool_name="extract_order",
                permission_category="read",
                input_payload={"message": message},
                output_payload={
                    "intent": extracted.intent.value,
                    "item_count": len(extracted.items),
                },
                status="succeeded",
            )
        )

        if extracted.intent == MessageIntent.CANCEL_ORDER:
            cancelled, _ = self.transition_task(
                task,
                to_state=WorkflowState.CANCELLED,
                step="cancelled_by_customer",
                event_type="customer.cancelled",
                idempotency_key=idempotency_key,
                payload={"message": message},
                actor_type=ActorType.CUSTOMER,
                actor_id=customer_code,
            )
            return WorkflowResumeResult(
                task=cancelled,
                deduplicated=False,
                clarification=None,
                reply_text="Pesanan Anda telah dibatalkan sesuai permintaan.",
            )

        # Preserve already-valid items; replace unresolved items with newly supplied clarification
        preserved_valid: list[OrderItemInput] = [
            OrderItemInput(
                product_query=it.requested_name,
                sku=str(it.match_metadata.get("matched_sku"))
                if it.match_metadata.get("matched_sku")
                else None,
                quantity=Decimal(it.requested_quantity),
                unit=it.requested_unit,
            )
            for it in task.draft.items
            if it.validation_status == ValidationStatus.VALID.value
        ]
        new_complete: list[OrderItemInput] = [
            OrderItemInput(
                product_query=item.mentioned_name,
                quantity=item.quantity,
                unit=item.unit,
            )
            for item in extracted.items
            if item.quantity is not None and item.unit is not None
        ]
        if extracted.intent == MessageIntent.REQUEST_CHANGE and new_complete:
            # Update/replace matching valid items rather than duplicating them
            if len(task.draft.items) == 1 and len(new_complete) == 1:
                merged_items = new_complete
            else:
                updated_names = {it.product_query.strip().lower() for it in new_complete}
                remaining_valid = [
                    it
                    for it in preserved_valid
                    if it.product_query.strip().lower() not in updated_names
                ]
                merged_items = remaining_valid + new_complete
        else:
            merged_items = preserved_valid + new_complete

        if not merged_items:
            raise ConflictError(
                code="CLARIFICATION_UNRESOLVED",
                message="Customer reply did not provide complete item details",
            )

        from_state = WorkflowState(task.workflow_state)
        validate_transition(from_state, WorkflowState.VALIDATING_ORDER)
        task.workflow_state = WorkflowState.VALIDATING_ORDER.value
        task.current_step = "revalidating_reply"
        self._db.flush()

        updated_task = self._orders.update_draft(
            str(task.id),
            items=merged_items,
            delivery_address=extracted.delivery_request,
            as_of=now,
        )
        final_state = WorkflowState(updated_task.workflow_state)

        event = WorkflowEventModel(
            order_task_id=updated_task.id,
            event_type="customer.replied",
            idempotency_key=idempotency_key,
            from_state=from_state.value,
            to_state=final_state.value,
            payload={"message": message},
            status="processed",
        )
        self._repo.add_event(event)
        updated_task.last_processed_event_id = event.id
        updated_task.current_step = (
            "quotation_ready"
            if final_state == WorkflowState.QUOTATION_READY
            else "awaiting_clarification"
        )
        updated_task.expires_at = (
            now + timedelta(hours=DEFAULT_CLARIFICATION_TIMEOUT_HOURS)
            if final_state == WorkflowState.WAITING_FOR_CUSTOMER
            else None
        )

        self._audit.record(
            order_task_id=updated_task.id,
            actor_type=ActorType.CUSTOMER,
            actor_id=customer_code,
            action="customer.replied",
            entity_type="order_task",
            entity_id=updated_task.task_number,
            details={"from_state": from_state.value, "to_state": final_state.value},
        )

        clarification: ClarificationMessageOutput | None = None
        reply_text: str | None = None
        if final_state == WorkflowState.WAITING_FOR_CUSTOMER:
            issue_list = format_customer_clarification_issues(updated_task, db=self._db)
            clarification = self._ai.generate_clarification(issue_list, ctx)
            reply_text = clarification.message
            self._repo.enqueue_outbox(
                OutboxEventModel(
                    order_task_id=updated_task.id,
                    event_type="clarification.requested",
                    payload={"message": reply_text},
                )
            )
        elif final_state == WorkflowState.QUOTATION_READY:
            reply_text = (
                "Terima kasih, pesanan Anda sudah lengkap dan rincian penawaran sedang disiapkan."
            )
            self._repo.enqueue_outbox(
                OutboxEventModel(
                    order_task_id=updated_task.id,
                    event_type="quotation.ready",
                    payload={"order_task_id": str(updated_task.id)},
                )
            )
        else:
            # Terminal customer-facing states (e.g. human_required from a stale
            # inventory snapshot, blocked, failed) must never end in silence:
            # tell the customer the order is under review instead.
            reply_text = format_resume_review_message()

        self._db.commit()
        return WorkflowResumeResult(
            task=self._orders.get_order(str(updated_task.id)),
            deduplicated=False,
            clarification=clarification,
            reply_text=reply_text,
        )

    def handle_step_failure(
        self,
        order_identifier: str,
        *,
        step: str,
        exc: Exception,
        max_attempts: int = DEFAULT_MAX_RETRIES,
        as_of: datetime | None = None,
    ) -> OrderTaskModel:
        """Apply TDD Section 7.7 retry policy: retry transient errors, escalate permanent ones."""
        task = self._orders.get_order(order_identifier)
        now = ensure_utc(as_of or utc_now())
        classification = classify_error(exc)

        if classification == ErrorClassification.TRANSIENT and task.retry_count < max_attempts:
            task.retry_count += 1
            delay_seconds = compute_backoff_seconds(task.retry_count)
            next_at = now + timedelta(seconds=delay_seconds)
            self._repo.add_event(
                WorkflowEventModel(
                    order_task_id=task.id,
                    event_type="workflow.retry_scheduled",
                    idempotency_key=f"retry:{task.id}:{step}:{task.retry_count}:{uuid4().hex[:6]}",
                    from_state=task.workflow_state,
                    to_state=task.workflow_state,
                    payload={"step": step, "attempt": task.retry_count, "error": str(exc)},
                    status="pending",
                    error_message=str(exc),
                )
            )
            self._repo.enqueue_outbox(
                OutboxEventModel(
                    order_task_id=task.id,
                    event_type="workflow.retry_step",
                    payload={"order_task_id": str(task.id), "step": step},
                    next_retry_at=next_at,
                )
            )
            self._audit.record(
                order_task_id=task.id,
                actor_type=ActorType.SYSTEM,
                action="workflow.retry_scheduled",
                entity_type="order_task",
                entity_id=task.task_number,
                details={"classification": classification.value, "attempt": task.retry_count},
            )
            self._db.commit()
            return self._orders.get_order(str(task.id))

        target_state = (
            WorkflowState.FAILED
            if classification == ErrorClassification.TRANSIENT
            else WorkflowState.HUMAN_REQUIRED
        )
        task.requires_attention = True
        task.attention_reason = str(exc)
        updated, _ = self.transition_task(
            task,
            to_state=target_state,
            step=step,
            event_type="workflow.step_failed",
            idempotency_key=f"fail:{task.id}:{step}:{uuid4().hex[:8]}",
            payload={
                "classification": classification.value,
                "error": str(exc),
                "retry_count": task.retry_count,
            },
        )
        return updated

    def expire_timed_out_workflows(self, *, as_of: datetime | None = None) -> list[OrderTaskModel]:
        """Mark waiting_for_customer workflows past expires_at as expired without losing drafts."""
        now = ensure_utc(as_of or utc_now())
        expired_tasks = self._repo.find_expired_waiting_tasks(as_of=now)
        results: list[OrderTaskModel] = []
        for task in expired_tasks:
            task.requires_attention = False
            task.attention_reason = "Customer clarification deadline expired"
            updated, _ = self.transition_task(
                task,
                to_state=WorkflowState.EXPIRED,
                step="expired_timeout",
                event_type="workflow.expired",
                idempotency_key=f"expire:{task.id}:{int(now.timestamp())}",
                payload={"expired_at": now.isoformat()},
            )
            results.append(updated)
        return results

    def publish_pending_outbox(
        self,
        publisher: Callable[[OutboxEventModel], None],
        *,
        as_of: datetime | None = None,
        max_attempts: int = 5,
    ) -> tuple[int, int]:
        """Publish due outbox events reliably; return (published_count, failed_count)."""
        now = ensure_utc(as_of or utc_now())
        pending = self._repo.list_pending_outbox(as_of=now)
        published = 0
        failed = 0
        for event in pending:
            try:
                publisher(event)
                event.status = "published"
                event.published_at = now
                event.last_error = None
                published += 1
            except Exception as exc:
                event.retry_count += 1
                event.last_error = str(exc)
                if event.retry_count >= max_attempts:
                    event.status = "failed"
                else:
                    event.next_retry_at = now + timedelta(
                        seconds=compute_backoff_seconds(event.retry_count)
                    )
                failed += 1
        self._db.commit()
        return published, failed

    def get_timeline(self, order_identifier: str) -> list[TimelineEntry]:
        """Return merged chronological workflow events and audit logs for an order task."""
        task = self._orders.get_order(order_identifier)
        events = self._repo.list_events_for_order(task.id)
        audits = self._audit.list_for_order(task.id)

        entries: list[TimelineEntry] = [
            TimelineEntry(
                entry_type="workflow_event",
                title=ev.event_type,
                actor_type="system",
                from_state=ev.from_state,
                to_state=ev.to_state,
                details=ev.payload,
                occurred_at=ensure_utc(ev.created_at),
            )
            for ev in events
        ]
        entries.extend(
            TimelineEntry(
                entry_type="audit_log",
                title=log.action,
                actor_type=log.actor_type,
                from_state=None,
                to_state=None,
                details=log.details,
                occurred_at=ensure_utc(log.created_at),
            )
            for log in audits
        )
        entries.sort(key=lambda item: item.occurred_at)
        return entries
