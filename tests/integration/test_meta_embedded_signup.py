"""Phase 19: Meta Embedded Signup code exchange (Graph API mocked, no network)."""

from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from apps.api.dependencies import get_settings
from modules.integrations.meta.api import routes as meta_routes
from modules.integrations.meta.embedded_signup import MetaEmbeddedSignupService
from modules.tenants.infrastructure.models import TenantWhatsAppConfigModel
from shared.config import Settings
from shared.exceptions.errors import ExternalServiceError, ValidationAppError


def _make_settings(**overrides: Any) -> Settings:
    base: dict[str, Any] = {
        "meta_app_id": "123456789",
        "meta_app_secret": "app-secret",
        "meta_embedded_signup_config_id": "cfg-1",
    }
    base.update(overrides)
    return Settings(**base)


def _graph_transport(requests: list[httpx.Request]) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        url = request.url.path
        params = dict(request.url.params)
        if url.endswith("/access_token") and "code" in params:
            return httpx.Response(200, json={"access_token": "short-token", "token_type": "bearer"})
        if "oauth/access_token" in url:
            assert params.get("fb_exchange_token") == "short-token"
            return httpx.Response(200, json={"access_token": "long-token"})
        if "whatsapp_business_accounts" in url:
            return httpx.Response(
                200,
                json={
                    "data": [
                        {"id": "waba-1", "name": "Toko Berkah", "verification_state": "verified"}
                    ]
                },
            )
        if url.endswith("/phone_numbers"):
            return httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "id": "pn-999",
                            "display_phone_number": "+62811000111",
                            "verified_name": "Toko Berkah",
                            "code_status": "CONNECTED",
                        }
                    ]
                },
            )
        return httpx.Response(404, json={"error": {"message": f"unexpected path {url}"}})

    return httpx.MockTransport(handler)


def _register_owner(client: TestClient, email: str) -> str:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "rahasia123",
            "full_name": "Meta Owner",
            "tenant_name": "Toko Meta",
        },
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["user"]["tenant_id"]


def test_exchange_code_stores_tenant_cloud_config(client: TestClient, db_session: Session) -> None:
    tenant_id = _register_owner(client, "meta.ok@test.test")
    seen: list[httpx.Request] = []

    service = MetaEmbeddedSignupService(
        db_session, _make_settings(), transport=_graph_transport(seen)
    )
    result = service.exchange_code(
        tenant_id=UUID(tenant_id),
        actor_id=uuid4(),
        code="signup-code",
    )

    assert result.phone_number_id == "pn-999"
    assert result.display_phone_number == "+62811000111"
    assert result.waba_id == "waba-1"

    config = db_session.scalar(
        select(TenantWhatsAppConfigModel).where(
            TenantWhatsAppConfigModel.tenant_id == UUID(tenant_id)
        )
    )
    assert config is not None
    assert config.whatsapp_mode == "cloud"
    assert config.whatsapp_access_token == "long-token"
    assert config.whatsapp_phone_number_id == "pn-999"
    assert config.whatsapp_app_secret == "app-secret"

    # The exchange hit all three Graph endpoints in order.
    paths = [httpx.URL(r.url).path for r in seen]
    assert any(p.endswith("/access_token") for p in paths)
    assert any("oauth/access_token" in p for p in paths)
    assert any("phone_numbers" in p for p in paths)


def test_exchange_requires_configuration(db_session: Session) -> None:
    service = MetaEmbeddedSignupService(
        db_session, _make_settings(meta_app_id="", meta_app_secret="")
    )
    with pytest.raises(ValidationAppError) as exc:
        service.exchange_code(
            tenant_id=uuid4(),
            actor_id=uuid4(),
            code="x",
        )
    assert exc.value.code == "META_SIGNUP_NOT_CONFIGURED"


def test_exchange_surfaces_graph_errors(db_session: Session) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"error": {"message": "Invalid verification code"}})

    service = MetaEmbeddedSignupService(
        db_session, _make_settings(), transport=httpx.MockTransport(handler)
    )
    with pytest.raises(ExternalServiceError) as exc:
        service.exchange_code(
            tenant_id=uuid4(),
            actor_id=uuid4(),
            code="bad-code",
        )
    assert exc.value.code == "META_GRAPH_ERROR"
    assert "Invalid verification code" in exc.value.message


def test_config_endpoint_reports_availability(client: TestClient) -> None:
    _register_owner(client, "meta.cfg@test.test")
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "meta.cfg@test.test", "password": "rahasia123"},
    )
    token = login.json()["data"]["access_token"]

    # Default (unconfigured) deployment: disabled, no ids exposed.
    default_cfg = client.get(
        "/api/v1/integrations/whatsapp/meta/config",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert default_cfg.status_code == 200, default_cfg.text
    data = default_cfg.json()["data"]
    assert data["enabled"] is False
    assert data["app_id"] is None
    assert data["config_id"] is None


def test_signup_route_exchanges_and_persists(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tenant_id = _register_owner(client, "meta.route@test.test")
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "meta.route@test.test", "password": "rahasia123"},
    )
    token = login.json()["data"]["access_token"]

    settings = _make_settings()
    seen: list[httpx.Request] = []
    transport = _graph_transport(seen)

    class _PatchedService(MetaEmbeddedSignupService):
        def _client(self) -> httpx.Client:
            return httpx.Client(transport=transport, timeout=5)

    monkeypatch.setattr(meta_routes, "MetaEmbeddedSignupService", _PatchedService)
    client.app.dependency_overrides[get_settings] = lambda: settings
    try:
        resp = client.post(
            "/api/v1/integrations/whatsapp/meta/embedded-signup",
            headers={"Authorization": f"Bearer {token}"},
            json={"code": "route-code"},
        )
    finally:
        client.app.dependency_overrides.pop(get_settings, None)

    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["phone_number_id"] == "pn-999"
    assert data["waba_id"] == "waba-1"

    config = db_session.scalar(
        select(TenantWhatsAppConfigModel).where(
            TenantWhatsAppConfigModel.tenant_id == UUID(tenant_id)
        )
    )
    assert config is not None
    assert config.whatsapp_mode == "cloud"
    assert config.whatsapp_phone_number_id == "pn-999"
