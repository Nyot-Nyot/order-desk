"""Workflow retry classification and backoff policy (TDD Section 7.7)."""

from enum import StrEnum

import httpx
from sqlalchemy.exc import OperationalError

from shared.exceptions.errors import (
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    ExternalServiceError,
    NotFoundError,
    ValidationAppError,
)


class ErrorClassification(StrEnum):
    """Whether an execution failure is eligible for automatic retry."""

    TRANSIENT = "transient"
    PERMANENT = "permanent"


def classify_error(exc: Exception) -> ErrorClassification:
    """Classify an error as transient (retryable) or permanent (non-retryable)."""
    if isinstance(
        exc,
        (
            ValidationAppError,
            AuthorizationError,
            AuthenticationError,
            NotFoundError,
            ConflictError,
        ),
    ):
        return ErrorClassification.PERMANENT

    if isinstance(
        exc,
        (
            ExternalServiceError,
            TimeoutError,
            ConnectionError,
            httpx.HTTPError,
            OperationalError,
        ),
    ):
        return ErrorClassification.TRANSIENT

    return ErrorClassification.PERMANENT


def compute_backoff_seconds(attempt: int, *, base_seconds: int = 30, max_seconds: int = 900) -> int:
    """Return exponential backoff interval in seconds capped at max_seconds."""
    if attempt <= 0:
        return base_seconds
    delay = base_seconds * int(2 ** (attempt - 1))
    return min(delay, max_seconds)
