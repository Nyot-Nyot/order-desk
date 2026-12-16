"""Unit tests for workflow state machine transitions and retry classification."""

import httpx
import pytest

from modules.orders.domain.rules import WorkflowState
from modules.workflows.domain.retry import (
    ErrorClassification,
    classify_error,
    compute_backoff_seconds,
)
from modules.workflows.domain.state_machine import validate_transition
from shared.exceptions.errors import (
    ConflictError,
    ExternalServiceError,
    ValidationAppError,
)


def test_allowed_and_disallowed_workflow_transitions() -> None:
    validate_transition(WorkflowState.VALIDATING_ORDER, WorkflowState.WAITING_FOR_CUSTOMER)
    validate_transition(WorkflowState.WAITING_FOR_CUSTOMER, WorkflowState.VALIDATING_ORDER)
    validate_transition(WorkflowState.CREATING_SALES_ORDER, WorkflowState.COMPLETED)

    # Terminal states cannot transition further
    with pytest.raises(ConflictError) as exc_info:
        validate_transition(WorkflowState.COMPLETED, WorkflowState.VALIDATING_ORDER)
    assert exc_info.value.code == "INVALID_WORKFLOW_TRANSITION"

    # Cannot jump directly from received to completed
    with pytest.raises(ConflictError):
        validate_transition(WorkflowState.RECEIVED, WorkflowState.COMPLETED)


def test_retry_policy_distinguishes_transient_and_permanent_errors() -> None:
    assert classify_error(ExternalServiceError()) == ErrorClassification.TRANSIENT
    assert classify_error(httpx.TimeoutException("timeout")) == ErrorClassification.TRANSIENT
    assert classify_error(ValidationAppError()) == ErrorClassification.PERMANENT
    assert classify_error(ConflictError()) == ErrorClassification.PERMANENT

    assert compute_backoff_seconds(1, base_seconds=10) == 10
    assert compute_backoff_seconds(2, base_seconds=10) == 20
    assert compute_backoff_seconds(10, base_seconds=10, max_seconds=300) == 300
