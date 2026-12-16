"""Tests for Phase 10 Task 5: readiness probe and structured correlation logging."""

import json
import logging

from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from apps.api.main import create_app
from shared.database.session import get_db
from shared.logging import (
    JsonLogFormatter,
    bind_request_id,
    get_request_id,
    reset_request_id,
)


class _BrokenSession:
    """Session double whose queries always fail."""

    def execute(self, *_args: object, **_kwargs: object) -> None:
        raise SQLAlchemyError("database is down")


def test_readiness_probe_reports_database_status(client: TestClient) -> None:
    """The readiness probe verifies the database and reports a ready service."""
    resp = client.get("/health/ready")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["status"] == "ready"
    assert data["database"] == "ok"


def test_readiness_probe_fails_when_database_is_unavailable(
    db_session,
) -> None:
    """An unreachable database makes the probe return 503 with a clear error code."""
    application = create_app()

    def _broken_db():
        yield _BrokenSession()

    application.dependency_overrides[get_db] = _broken_db
    with TestClient(application) as test_client:
        resp = test_client.get("/health/ready")
    assert resp.status_code == 503
    assert resp.json()["error"]["code"] == "DATABASE_UNAVAILABLE"


def test_requests_receive_correlation_id_header(client: TestClient) -> None:
    """Every response carries a correlation id, and an inbound one is preserved."""
    generated = client.get("/health")
    assert generated.status_code == 200
    assert generated.headers.get("X-Request-ID")

    provided = client.get("/health", headers={"X-Request-ID": "corr-123"})
    assert provided.headers.get("X-Request-ID") == "corr-123"


def test_json_log_formatter_emits_structured_record() -> None:
    """The JSON formatter renders one JSON document per record with correlation data."""
    formatter = JsonLogFormatter()
    record = logging.LogRecord(
        name="orderdesk.api",
        level=logging.INFO,
        pathname=__file__,
        lineno=10,
        msg="request_completed",
        args=(),
        exc_info=None,
    )
    record.request_id = "corr-abc"
    record.status_code = 200
    record.duration_ms = 12.5

    payload = json.loads(formatter.format(record))
    assert payload["message"] == "request_completed"
    assert payload["level"] == "INFO"
    assert payload["logger"] == "orderdesk.api"
    assert payload["request_id"] == "corr-abc"
    assert payload["status_code"] == 200
    assert payload["duration_ms"] == 12.5
    assert "timestamp" in payload


def test_request_id_context_is_scoped() -> None:
    """Correlation ids are bound to the context and restored afterwards."""
    assert get_request_id() is None
    token = bind_request_id("ctx-1")
    try:
        assert get_request_id() == "ctx-1"
    finally:
        reset_request_id(token)
    assert get_request_id() is None


def test_unhandled_errors_return_the_standard_error_envelope() -> None:
    """Unexpected failures become a 500 envelope instead of a raw traceback."""
    application = create_app()

    @application.get("/boom")
    def _boom() -> None:
        raise RuntimeError("kaboom")

    with TestClient(application, raise_server_exceptions=False) as test_client:
        resp = test_client.get("/boom")

    assert resp.status_code == 500
    payload = resp.json()
    assert payload["success"] is False
    assert payload["error"]["code"] == "INTERNAL_SERVER_ERROR"
    assert resp.headers.get("X-Request-ID")
