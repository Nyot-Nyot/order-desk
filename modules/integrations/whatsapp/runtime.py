"""Runtime WhatsApp configuration helper for non-production live booth demos."""

from __future__ import annotations

from urllib.parse import urlparse
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from modules.audit.application.services import AuditService
from modules.audit.domain.enums import ActorType
from modules.settings.infrastructure.repositories import AutomationPolicyRepository
from shared.config import Settings
from shared.exceptions.errors import AuthorizationError, ValidationAppError

WHATSAPP_RUNTIME_POLICY_KEY = "whatsapp_runtime_config"
_VALID_MODES = {"mock", "web_bridge", "cloud"}
# Sentinel returned instead of the real bridge secret by settings APIs.
# If a client saves a policy value containing this mask (e.g. an unchanged
# edit round-trip), the stored secret must be preserved, never overwritten
# with the mask itself.
BRIDGE_SECRET_MASK = "***"
# Policy keys whose values are credentials and must never be returned raw.
SECRET_POLICY_KEYS = ("bridge_secret", "whatsapp_access_token", "whatsapp_app_secret")


def mask_whatsapp_runtime_policy_value(value: object) -> object:
    """Return a copy of a runtime-config policy value with all secrets masked."""
    if not isinstance(value, dict):
        return value
    masked = dict(value)
    for key in SECRET_POLICY_KEYS:
        secret = masked.get(key)
        if isinstance(secret, str) and secret.strip():
            masked[key] = BRIDGE_SECRET_MASK
    return masked


def restore_masked_bridge_secret(
    existing: object, incoming: dict[str, object]
) -> dict[str, object]:
    """Preserve stored secrets when an update carries only the mask."""
    restored = dict(incoming)
    changed = False
    if isinstance(existing, dict):
        for key in SECRET_POLICY_KEYS:
            if restored.get(key) == BRIDGE_SECRET_MASK:
                secret = existing.get(key)
                if isinstance(secret, str) and secret.strip():
                    restored[key] = secret
                    changed = True
    return restored if changed else incoming


def _validate_bridge_url(raw_url: str) -> str:
    cleaned = raw_url.strip().rstrip("/")
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValidationAppError(
            code="INVALID_BRIDGE_URL",
            message="URL bridge WhatsApp harus diawali http:// atau https:// dengan host valid.",
        )
    return cleaned


def _apply_raw_whatsapp_overrides(settings: Settings, raw: dict) -> Settings:
    """Apply a raw WhatsApp override mapping onto settings (shared by global/tenant paths)."""
    updates: dict[str, object] = {}
    mode = str(raw.get("whatsapp_mode") or "").strip().lower()
    if mode in _VALID_MODES:
        updates["whatsapp_mode"] = mode

    bridge_url = str(raw.get("bridge_url") or "").strip().rstrip("/")
    if bridge_url:
        updates["whatsapp_bridge_url"] = bridge_url

    bridge_secret = raw.get("bridge_secret")
    if (
        isinstance(bridge_secret, str)
        and bridge_secret.strip()
        and bridge_secret.strip() != BRIDGE_SECRET_MASK
    ):
        updates["whatsapp_bridge_secret"] = bridge_secret.strip()

    # Meta Cloud API credentials (self-setup without env redeploy).
    for policy_key, setting_name in (
        ("whatsapp_access_token", "whatsapp_access_token"),
        ("whatsapp_app_secret", "whatsapp_app_secret"),
        ("whatsapp_phone_number_id", "whatsapp_phone_number_id"),
        ("whatsapp_verify_token", "whatsapp_verify_token"),
    ):
        raw_value = raw.get(policy_key)
        if (
            isinstance(raw_value, str)
            and raw_value.strip()
            and raw_value.strip() != BRIDGE_SECRET_MASK
        ):
            updates[setting_name] = raw_value.strip()

    if not updates:
        return settings
    return settings.model_copy(update=updates)


def resolve_whatsapp_settings(
    settings: Settings, db: Session, tenant_id: UUID | None = None
) -> Settings:
    """Apply active runtime WhatsApp overrides from DB in non-production environments.

    Per-tenant configuration (when ``tenant_id`` is given and a config row
    exists) takes precedence over the legacy global policy.
    """
    if settings.app_env.strip().lower() == "production":
        return settings
    from modules.tenants.application.services import get_default_tenant, get_whatsapp_config
    from modules.tenants.infrastructure.models import TenantModel

    if tenant_id is not None:
        try:
            config = get_whatsapp_config(db, tenant_id)
        except SQLAlchemyError:
            config = None
        if config is not None:
            raw_tenant = {
                "whatsapp_mode": config.whatsapp_mode,
                "bridge_url": config.bridge_url,
                "bridge_secret": config.bridge_secret,
                "whatsapp_access_token": config.whatsapp_access_token,
                "whatsapp_phone_number_id": config.whatsapp_phone_number_id,
                "whatsapp_app_secret": config.whatsapp_app_secret,
                "whatsapp_verify_token": config.whatsapp_verify_token,
            }
            return _apply_raw_whatsapp_overrides(settings, raw_tenant)
        # Without a per-tenant config only the default tenant inherits the
        # legacy global policy; other tenants start from a clean "not
        # connected" state so demo/instance settings never leak into (or get
        # borrowed by) a newly registered store.
        tenant = db.get(TenantModel, tenant_id)
        if tenant is not None and tenant.slug != "default":
            return settings.model_copy(
                update={
                    "whatsapp_mode": "mock",
                    "whatsapp_bridge_url": "",
                    "whatsapp_bridge_secret": "",
                    "whatsapp_access_token": "",
                    "whatsapp_app_secret": "",
                    "whatsapp_phone_number_id": "",
                    "whatsapp_verify_token": "",
                }
            )
    try:
        policy = AutomationPolicyRepository(db).get_by_key(
            WHATSAPP_RUNTIME_POLICY_KEY, get_default_tenant(db)
        )
    except SQLAlchemyError:
        return settings
    if policy is None or not policy.is_active or not isinstance(policy.policy_value, dict):
        return settings

    return _apply_raw_whatsapp_overrides(settings, policy.policy_value)


def update_whatsapp_runtime_config(
    db: Session,
    *,
    settings: Settings,
    actor_id: UUID,
    whatsapp_mode: str,
    bridge_url: str | None = None,
    bridge_secret: str | None = None,
    whatsapp_access_token: str | None = None,
    whatsapp_phone_number_id: str | None = None,
    whatsapp_app_secret: str | None = None,
    whatsapp_verify_token: str | None = None,
    tenant_id: UUID | None = None,
) -> Settings:
    """Persist runtime WhatsApp transport settings for live booth demos."""
    if settings.app_env.strip().lower() == "production":
        raise AuthorizationError(
            code="DEMO_DISABLED_IN_PRODUCTION",
            message="Pengaturan WhatsApp demo dinonaktifkan pada environment production",
        )

    normalized_mode = whatsapp_mode.strip().lower()
    if normalized_mode not in _VALID_MODES:
        raise ValidationAppError(
            code="INVALID_WHATSAPP_MODE",
            message="Mode WhatsApp harus salah satu dari: mock, web_bridge, cloud",
        )

    if tenant_id is not None:
        return _update_tenant_whatsapp_config(
            db,
            settings=settings,
            actor_id=actor_id,
            tenant_id=tenant_id,
            normalized_mode=normalized_mode,
            bridge_url=bridge_url,
            bridge_secret=bridge_secret,
            whatsapp_access_token=whatsapp_access_token,
            whatsapp_phone_number_id=whatsapp_phone_number_id,
            whatsapp_app_secret=whatsapp_app_secret,
            whatsapp_verify_token=whatsapp_verify_token,
        )

    from modules.tenants.application.services import get_default_tenant

    default_tenant = get_default_tenant(db)
    repo = AutomationPolicyRepository(db)
    existing = repo.get_by_key(WHATSAPP_RUNTIME_POLICY_KEY, default_tenant)
    existing_val = (
        existing.policy_value
        if existing is not None and isinstance(existing.policy_value, dict)
        else {}
    )

    fallback_url = (
        str(existing_val.get("bridge_url") or settings.whatsapp_bridge_url or "")
        .strip()
        .rstrip("/")
    )
    resolved_url = (
        _validate_bridge_url(bridge_url)
        if bridge_url is not None and bridge_url.strip()
        else fallback_url
    )
    if normalized_mode == "web_bridge":
        if not resolved_url:
            raise ValidationAppError(
                code="BRIDGE_URL_REQUIRED",
                message="Masukkan URL publik bridge (misal URL Cloudflare Tunnel https://...trycloudflare.com).",
            )
        resolved_url = _validate_bridge_url(resolved_url)

    if bridge_secret is None:
        resolved_secret = str(existing_val.get("bridge_secret") or "")
    else:
        resolved_secret = bridge_secret.strip()

    def _resolve_secret(key: str, incoming: str | None) -> str:
        if incoming is None or incoming.strip() == BRIDGE_SECRET_MASK:
            return str(existing_val.get(key) or "")
        return incoming.strip()

    resolved_access_token = _resolve_secret("whatsapp_access_token", whatsapp_access_token)
    resolved_app_secret = _resolve_secret("whatsapp_app_secret", whatsapp_app_secret)
    resolved_phone_id = (
        str(existing_val.get("whatsapp_phone_number_id") or "")
        if whatsapp_phone_number_id is None
        else whatsapp_phone_number_id.strip()
    )
    resolved_verify_token = (
        str(existing_val.get("whatsapp_verify_token") or "")
        if whatsapp_verify_token is None or not whatsapp_verify_token.strip()
        else whatsapp_verify_token.strip()
    )

    repo.upsert(
        policy_key=WHATSAPP_RUNTIME_POLICY_KEY,
        policy_value={
            "whatsapp_mode": normalized_mode,
            "bridge_url": resolved_url,
            "bridge_secret": resolved_secret,
            "whatsapp_access_token": resolved_access_token,
            "whatsapp_phone_number_id": resolved_phone_id,
            "whatsapp_app_secret": resolved_app_secret,
            "whatsapp_verify_token": resolved_verify_token,
        },
        description="Runtime WhatsApp bridge settings for non-production live booth demos",
        is_active=True,
        tenant=default_tenant,
    )
    AuditService(db).record(
        actor_type=ActorType.USER,
        actor_id=str(actor_id),
        action="dashboard.whatsapp_runtime_updated",
        entity_type="integration",
        entity_id="whatsapp_live",
        details={
            "whatsapp_mode": normalized_mode,
            "bridge_url": resolved_url,
            "has_bridge_secret": bool(resolved_secret),
            "has_whatsapp_access_token": bool(resolved_access_token),
            "has_whatsapp_app_secret": bool(resolved_app_secret),
            "whatsapp_phone_number_id": resolved_phone_id or None,
        },
    )
    db.commit()
    return resolve_whatsapp_settings(settings, db)


def _update_tenant_whatsapp_config(
    db: Session,
    *,
    settings: Settings,
    actor_id: UUID,
    tenant_id: UUID,
    normalized_mode: str,
    bridge_url: str | None,
    bridge_secret: str | None,
    whatsapp_access_token: str | None,
    whatsapp_phone_number_id: str | None,
    whatsapp_app_secret: str | None,
    whatsapp_verify_token: str | None,
) -> Settings:
    """Persist WhatsApp settings for one tenant (Phase 17 self-setup)."""
    from modules.tenants.application.services import (
        get_whatsapp_config,
        upsert_whatsapp_config,
    )

    existing = get_whatsapp_config(db, tenant_id)
    existing_val: dict[str, object] = {}
    if existing is not None:
        existing_val = {
            "bridge_url": existing.bridge_url,
            "bridge_secret": existing.bridge_secret,
            "whatsapp_access_token": existing.whatsapp_access_token,
            "whatsapp_app_secret": existing.whatsapp_app_secret,
            "whatsapp_phone_number_id": existing.whatsapp_phone_number_id,
            "whatsapp_verify_token": existing.whatsapp_verify_token,
        }

    fallback_url = str(existing_val.get("bridge_url") or settings.whatsapp_bridge_url or "")
    fallback_url = fallback_url.strip().rstrip("/")
    resolved_url = (
        _validate_bridge_url(bridge_url)
        if bridge_url is not None and bridge_url.strip()
        else fallback_url
    )
    if normalized_mode == "web_bridge":
        if not resolved_url:
            raise ValidationAppError(
                code="BRIDGE_URL_REQUIRED",
                message="Masukkan URL publik bridge (misal URL Cloudflare Tunnel https://...trycloudflare.com).",
            )
        resolved_url = _validate_bridge_url(resolved_url)

    def _resolve_secret(key: str, incoming: str | None) -> str:
        if incoming is None or incoming.strip() == BRIDGE_SECRET_MASK:
            return str(existing_val.get(key) or "")
        return incoming.strip()

    resolved_secret = _resolve_secret("bridge_secret", bridge_secret)
    resolved_access_token = _resolve_secret("whatsapp_access_token", whatsapp_access_token)
    resolved_app_secret = _resolve_secret("whatsapp_app_secret", whatsapp_app_secret)
    resolved_phone_id = (
        str(existing_val.get("whatsapp_phone_number_id") or "")
        if whatsapp_phone_number_id is None
        else whatsapp_phone_number_id.strip()
    )
    resolved_verify_token = (
        str(existing_val.get("whatsapp_verify_token") or "")
        if whatsapp_verify_token is None or not whatsapp_verify_token.strip()
        else whatsapp_verify_token.strip()
    )

    upsert_whatsapp_config(
        db,
        tenant_id,
        whatsapp_mode=normalized_mode,
        bridge_url=resolved_url,
        bridge_secret=resolved_secret,
        whatsapp_access_token=resolved_access_token,
        whatsapp_phone_number_id=resolved_phone_id,
        whatsapp_app_secret=resolved_app_secret,
        whatsapp_verify_token=resolved_verify_token,
    )
    AuditService(db).record(
        actor_type=ActorType.USER,
        actor_id=str(actor_id),
        action="dashboard.whatsapp_runtime_updated",
        entity_type="integration",
        entity_id="whatsapp_live",
        tenant_id=tenant_id,
        details={
            "whatsapp_mode": normalized_mode,
            "bridge_url": resolved_url,
            "has_bridge_secret": bool(resolved_secret),
            "has_whatsapp_access_token": bool(resolved_access_token),
            "has_whatsapp_app_secret": bool(resolved_app_secret),
            "whatsapp_phone_number_id": resolved_phone_id or None,
        },
    )
    db.commit()
    return resolve_whatsapp_settings(settings, db, tenant_id=tenant_id)
