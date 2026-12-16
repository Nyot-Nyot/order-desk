"""Approvals API schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class ApprovalDecisionRequest(BaseModel):
    """Optional note when approving or rejecting an approval request."""

    note: str | None = None


class ApprovalResponse(BaseModel):
    """Serialized approval request."""

    id: UUID
    order_task_id: UUID
    task_number: str | None = None
    customer_name: str | None = None
    workflow_state: str | None = None
    quotation_id: UUID | None
    approval_type: str
    reason: str
    policy_rule: str
    requested_action: str
    context_snapshot: dict[str, object]
    status: str
    decided_by_user_id: UUID | None
    decision_note: str | None
    decided_at: datetime | None
    created_at: datetime
