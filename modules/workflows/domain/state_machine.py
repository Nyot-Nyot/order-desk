"""Explicit workflow state machine enforcing valid lifecycle transitions (TDD Section 7.2-7.3)."""

from modules.orders.domain.rules import WorkflowState
from shared.exceptions.errors import ConflictError

TERMINAL_WORKFLOW_STATES: frozenset[WorkflowState] = frozenset(
    {
        WorkflowState.COMPLETED,
        WorkflowState.CANCELLED,
        WorkflowState.EXPIRED,
        WorkflowState.FAILED,
    }
)

ALLOWED_TRANSITIONS: dict[WorkflowState, frozenset[WorkflowState]] = {
    WorkflowState.RECEIVED: frozenset(
        {
            WorkflowState.IDENTIFYING_CUSTOMER,
            WorkflowState.INTERPRETING_ORDER,
            WorkflowState.VALIDATING_ORDER,
            WorkflowState.HUMAN_REQUIRED,
            WorkflowState.CANCELLED,
            WorkflowState.FAILED,
        }
    ),
    WorkflowState.IDENTIFYING_CUSTOMER: frozenset(
        {
            WorkflowState.INTERPRETING_ORDER,
            WorkflowState.WAITING_FOR_CUSTOMER,
            WorkflowState.HUMAN_REQUIRED,
            WorkflowState.BLOCKED,
            WorkflowState.CANCELLED,
            WorkflowState.FAILED,
        }
    ),
    WorkflowState.INTERPRETING_ORDER: frozenset(
        {
            WorkflowState.MATCHING_PRODUCTS,
            WorkflowState.VALIDATING_ORDER,
            WorkflowState.WAITING_FOR_CUSTOMER,
            WorkflowState.HUMAN_REQUIRED,
            WorkflowState.BLOCKED,
            WorkflowState.CANCELLED,
            WorkflowState.FAILED,
        }
    ),
    WorkflowState.MATCHING_PRODUCTS: frozenset(
        {
            WorkflowState.VALIDATING_ORDER,
            WorkflowState.WAITING_FOR_CUSTOMER,
            WorkflowState.HUMAN_REQUIRED,
            WorkflowState.CANCELLED,
            WorkflowState.FAILED,
        }
    ),
    WorkflowState.VALIDATING_ORDER: frozenset(
        {
            WorkflowState.QUOTATION_READY,
            WorkflowState.WAITING_FOR_CUSTOMER,
            WorkflowState.WAITING_FOR_APPROVAL,
            WorkflowState.HUMAN_REQUIRED,
            WorkflowState.BLOCKED,
            WorkflowState.CANCELLED,
            WorkflowState.FAILED,
        }
    ),
    WorkflowState.WAITING_FOR_CUSTOMER: frozenset(
        {
            WorkflowState.INTERPRETING_ORDER,
            WorkflowState.VALIDATING_ORDER,
            WorkflowState.QUOTATION_READY,
            WorkflowState.WAITING_FOR_APPROVAL,
            WorkflowState.CREATING_SALES_ORDER,
            WorkflowState.HUMAN_REQUIRED,
            WorkflowState.EXPIRED,
            WorkflowState.CANCELLED,
            WorkflowState.FAILED,
        }
    ),
    WorkflowState.WAITING_FOR_APPROVAL: frozenset(
        {
            WorkflowState.QUOTATION_READY,
            WorkflowState.VALIDATING_ORDER,
            WorkflowState.CREATING_SALES_ORDER,
            WorkflowState.HUMAN_REQUIRED,
            WorkflowState.CANCELLED,
            WorkflowState.FAILED,
        }
    ),
    WorkflowState.QUOTATION_READY: frozenset(
        {
            WorkflowState.WAITING_FOR_CUSTOMER,
            WorkflowState.WAITING_FOR_APPROVAL,
            WorkflowState.VALIDATING_ORDER,
            WorkflowState.CREATING_SALES_ORDER,
            WorkflowState.HUMAN_REQUIRED,
            WorkflowState.EXPIRED,
            WorkflowState.CANCELLED,
            WorkflowState.FAILED,
        }
    ),
    WorkflowState.CREATING_SALES_ORDER: frozenset(
        {
            WorkflowState.COMPLETED,
            WorkflowState.HUMAN_REQUIRED,
            WorkflowState.BLOCKED,
            WorkflowState.FAILED,
        }
    ),
    WorkflowState.BLOCKED: frozenset(
        {
            WorkflowState.VALIDATING_ORDER,
            WorkflowState.WAITING_FOR_CUSTOMER,
            WorkflowState.HUMAN_REQUIRED,
            WorkflowState.CANCELLED,
            WorkflowState.FAILED,
        }
    ),
    WorkflowState.HUMAN_REQUIRED: frozenset(
        {
            WorkflowState.VALIDATING_ORDER,
            WorkflowState.WAITING_FOR_CUSTOMER,
            WorkflowState.WAITING_FOR_APPROVAL,
            WorkflowState.QUOTATION_READY,
            WorkflowState.CREATING_SALES_ORDER,
            WorkflowState.CANCELLED,
            WorkflowState.FAILED,
        }
    ),
    WorkflowState.COMPLETED: frozenset(),
    WorkflowState.CANCELLED: frozenset(),
    WorkflowState.EXPIRED: frozenset(),
    WorkflowState.FAILED: frozenset(),
}


def validate_transition(from_state: WorkflowState, to_state: WorkflowState) -> None:
    """Ensure transition from_state -> to_state is allowed; raise ConflictError otherwise."""
    if from_state == to_state:
        return
    allowed = ALLOWED_TRANSITIONS.get(from_state, frozenset())
    if to_state not in allowed:
        raise ConflictError(
            code="INVALID_WORKFLOW_TRANSITION",
            message=f"Transition '{from_state.value}' -> '{to_state.value}' is not permitted",
        )
