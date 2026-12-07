"""Orders domain enums and validation aggregation rules."""

from enum import StrEnum


class WorkflowState(StrEnum):
    """Explicit order task lifecycle states (TDD Section 7.2)."""

    RECEIVED = "received"
    IDENTIFYING_CUSTOMER = "identifying_customer"
    INTERPRETING_ORDER = "interpreting_order"
    MATCHING_PRODUCTS = "matching_products"
    VALIDATING_ORDER = "validating_order"
    WAITING_FOR_CUSTOMER = "waiting_for_customer"
    WAITING_FOR_APPROVAL = "waiting_for_approval"
    QUOTATION_READY = "quotation_ready"
    CREATING_SALES_ORDER = "creating_sales_order"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    EXPIRED = "expired"
    BLOCKED = "blocked"
    HUMAN_REQUIRED = "human_required"
    FAILED = "failed"


class ValidationStatus(StrEnum):
    """Item and order validation outcome statuses (PRD FR-VAL-06)."""

    PENDING = "pending"
    VALID = "valid"
    REQUIRES_CLARIFICATION = "requires_clarification"
    PARTIALLY_AVAILABLE = "partially_available"
    INVALID = "invalid"
    REQUIRES_HUMAN_REVIEW = "requires_human_review"
    SOURCE_UNAVAILABLE = "source_unavailable"


_STATUS_SEVERITY: dict[ValidationStatus, int] = {
    ValidationStatus.REQUIRES_HUMAN_REVIEW: 6,
    ValidationStatus.SOURCE_UNAVAILABLE: 5,
    ValidationStatus.INVALID: 4,
    ValidationStatus.REQUIRES_CLARIFICATION: 3,
    ValidationStatus.PARTIALLY_AVAILABLE: 2,
    ValidationStatus.PENDING: 1,
    ValidationStatus.VALID: 0,
}


def aggregate_validation_status(statuses: list[ValidationStatus]) -> ValidationStatus:
    """Compute overall order validation status from customer + item statuses."""
    if not statuses:
        return ValidationStatus.INVALID
    return max(statuses, key=lambda st: _STATUS_SEVERITY[st])


def workflow_state_for_validation(status: ValidationStatus) -> WorkflowState:
    """Map deterministic validation result to initial workflow state."""
    if status == ValidationStatus.VALID:
        return WorkflowState.QUOTATION_READY
    if status in (
        ValidationStatus.REQUIRES_CLARIFICATION,
        ValidationStatus.PARTIALLY_AVAILABLE,
    ):
        return WorkflowState.WAITING_FOR_CUSTOMER
    return WorkflowState.HUMAN_REQUIRED
