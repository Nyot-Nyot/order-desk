"""Audit API schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class AuditLogResponse(BaseModel):
    """Serialized append-only audit log entry."""

    id: UUID
    order_task_id: UUID | None
    actor_type: str
    actor_id: str | None
    action: str
    entity_type: str
    entity_id: str
    details: dict[str, object]
    created_at: datetime
