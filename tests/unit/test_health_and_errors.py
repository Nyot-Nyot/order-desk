"""Tests for FastAPI healthcheck and standardized error responses."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.main import create_app
from shared.exceptions.errors import NotFoundError


def test_healthcheck_returns_standard_envelope() -> None:
    app = create_app()
    client = TestClient(app)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "success": True,
        "data": {"status": "ok", "service": "OrderDesk"},
        "error": None,
    }


def test_app_error_returns_standard_error_envelope() -> None:
    app: FastAPI = create_app()

    @app.get("/boom")
    def boom() -> None:
        raise NotFoundError(code="ORDER_NOT_FOUND", message="Order task was not found")

    client = TestClient(app)
    response = client.get("/boom")

    assert response.status_code == 404
    assert response.json() == {
        "success": False,
        "data": None,
        "error": {
            "code": "ORDER_NOT_FOUND",
            "message": "Order task was not found",
            "details": None,
        },
    }
