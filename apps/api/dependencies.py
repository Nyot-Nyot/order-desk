"""FastAPI dependency injection helpers for DB, Auth, and RBAC."""

from collections.abc import Callable
from dataclasses import replace
from typing import Annotated

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from modules.agent.application.ports import AIProvider
from modules.agent.infrastructure.mock_provider import DeterministicMockAIProvider
from modules.agent.infrastructure.nvidia_nim import NvidiaNimAIProvider
from modules.auth.application.ports import AuthGateway
from modules.auth.application.services import AuthService
from modules.auth.infrastructure.local_demo_auth import LocalDemoAuthGateway
from modules.auth.infrastructure.supabase_auth import SupabaseAuthGateway
from modules.integrations.stt.adapters import MockSTTProvider, OpenAICompatibleSTTProvider
from modules.integrations.stt.ports import STTProvider
from modules.integrations.whatsapp.contracts import WhatsAppGateway
from modules.integrations.whatsapp.factory import build_whatsapp_gateway
from modules.integrations.whatsapp.runtime import resolve_whatsapp_settings
from modules.orders.application.ports import SalesOrderGateway
from modules.orders.infrastructure.gateway import (
    InternalDatabaseSalesOrderGateway,
    WebhookSalesOrderGateway,
)
from modules.tenants.application.services import resolve_tenant_for_user
from modules.tenants.infrastructure.models import TenantModel
from modules.users.application.services import UserProvisioningService
from modules.users.domain.entities import AuthenticatedUser
from modules.users.infrastructure.repositories import UserRepository
from shared.config import Settings, get_settings
from shared.database.session import get_db
from shared.exceptions.errors import AuthenticationError, AuthorizationError
from shared.security.rbac import Permission, has_permission


def get_ai_provider(settings: Annotated[Settings, Depends(get_settings)]) -> AIProvider:
    """Provide configured AIProvider adapter (OpenAI-compatible LLM or deterministic mock).

    ``nvidia_nim`` and ``openai_compatible`` both speak the OpenAI
    ``/chat/completions`` protocol; the base URL, API key, and model come from
    ``AI_BASE_URL`` / ``AI_API_KEY`` / ``AI_MODEL`` so any compatible gateway
    (NVIDIA NIM, Neon AI Gateway, others) can be plugged in through env alone.
    """
    if settings.ai_provider.strip().lower() in ("nvidia_nim", "openai_compatible", "openai"):
        return NvidiaNimAIProvider(settings)
    return DeterministicMockAIProvider()


def get_auth_gateway(
    settings: Annotated[Settings, Depends(get_settings)],
    db: Annotated[Session, Depends(get_db)],
) -> AuthGateway:
    """Provide configured Auth gateway (Supabase Auth by default, or non-prod local_demo)."""
    if (
        settings.auth_mode.strip().lower() == "local_demo"
        and settings.app_env.strip().lower() != "production"
    ):
        return LocalDemoAuthGateway(settings, db)
    return SupabaseAuthGateway(settings)


def get_sales_order_gateway(
    settings: Annotated[Settings, Depends(get_settings)],
) -> SalesOrderGateway:
    """Provide configured SalesOrderGateway implementation.

    Defaults to the internal database gateway (MVP); the external ERP webhook adapter is
    only used when `SALES_ORDER_GATEWAY_MODE=webhook` is configured explicitly.
    """
    if settings.sales_order_gateway_mode.strip().lower() == "webhook":
        return WebhookSalesOrderGateway(
            url=settings.sales_order_webhook_url,
            secret=settings.sales_order_webhook_secret,
            timeout_seconds=settings.sales_order_webhook_timeout_seconds,
        )
    return InternalDatabaseSalesOrderGateway()


def get_stt_provider(settings: Annotated[Settings, Depends(get_settings)]) -> STTProvider:
    """Provide configured Speech-to-Text provider (HTTP adapter or deterministic mock)."""
    if settings.stt_provider.strip().lower() in ("http", "openai", "nvidia_nim"):
        return OpenAICompatibleSTTProvider(settings)
    return MockSTTProvider()


def get_auth_service(
    db: Annotated[Session, Depends(get_db)],
    gateway: Annotated[AuthGateway, Depends(get_auth_gateway)],
) -> AuthService:
    """Provide AuthService instance bound to current request DB session."""
    return AuthService(gateway=gateway, users=UserRepository(db))


def get_optional_current_user(
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
    db: Annotated[Session, Depends(get_db)],
    authorization: Annotated[str | None, Header()] = None,
) -> AuthenticatedUser | None:
    """Best-effort authentication for endpoints that also serve anonymous callers.

    Webhooks (Meta) call without a session; authenticated dashboard callers get
    their tenant resolved so tenant-specific gateways can be built. Any auth
    failure degrades to ``None`` instead of raising.
    """
    if not authorization:
        return None
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    try:
        user = auth_service.authenticate_token(token.strip())
    except AuthenticationError:
        return None
    tenant = resolve_tenant_for_user(db, user.id)
    return replace(user, tenant_id=tenant.id, tenant_name=tenant.name)


def get_whatsapp_gateway(
    settings: Annotated[Settings, Depends(get_settings)],
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[AuthenticatedUser | None, Depends(get_optional_current_user)] = None,
) -> WhatsAppGateway:
    """Provide configured WhatsApp gateway (Cloud API, Web bridge, or offline mock).

    When the caller is authenticated the gateway is built from that user's
    tenant configuration; anonymous callers (webhooks) fall back to the
    default/global configuration.
    """
    tenant_id = user.tenant_id if user is not None else None
    return build_whatsapp_gateway(resolve_whatsapp_settings(settings, db, tenant_id=tenant_id))


def get_user_provisioning_service(
    db: Annotated[Session, Depends(get_db)],
    gateway: Annotated[AuthGateway, Depends(get_auth_gateway)],
) -> UserProvisioningService:
    """Provide UserProvisioningService bound to the request DB session."""
    return UserProvisioningService(db, gateway=gateway, users=UserRepository(db))


def extract_bearer_token(authorization: Annotated[str | None, Header()] = None) -> str:
    """Parse Bearer token from Authorization header."""
    if not authorization:
        raise AuthenticationError(message="Missing Authorization header", code="UNAUTHORIZED")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise AuthenticationError(message="Invalid Authorization header", code="UNAUTHORIZED")
    return token.strip()


def get_current_user(
    token: Annotated[str, Depends(extract_bearer_token)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
    db: Annotated[Session, Depends(get_db)],
) -> AuthenticatedUser:
    """Resolve and verify the currently authenticated OrderDesk user.

    The returned user carries the resolved tenant (their own tenant, or the
    legacy default tenant) for tenant-scoped queries.
    """
    user = auth_service.authenticate_token(token)
    tenant = resolve_tenant_for_user(db, user.id)
    return replace(user, tenant_id=tenant.id, tenant_name=tenant.name)


def get_current_tenant(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> TenantModel:
    """Return the tenant the currently authenticated user operates in."""
    return resolve_tenant_for_user(db, user.id)


def require_permission(permission: Permission) -> Callable[[AuthenticatedUser], AuthenticatedUser]:
    """Return a dependency enforcing a specific RBAC permission on the backend."""

    def _checker(
        user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    ) -> AuthenticatedUser:
        if not has_permission(user.role, permission):
            raise AuthorizationError(
                message=f"Role '{user.role.value}' lacks permission '{permission.value}'",
            )
        return user

    return _checker
