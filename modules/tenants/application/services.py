"""Tenant resolution and WhatsApp configuration helpers.

Multi-tenancy model (Phase 17): one owner user defaults to one tenant (toko).
Legacy rows without ``tenant_id`` belong to the default tenant, which keeps
pre-existing single-tenant data and tests working unchanged.
"""

import re
from uuid import UUID, uuid4

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from modules.tenants.infrastructure.models import TenantModel, TenantWhatsAppConfigModel
from modules.users.infrastructure.models import UserModel

DEFAULT_TENANT_SLUG = "default"
DEFAULT_TENANT_NAME = "Toko Default (Demo)"


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    return slug[:60] or "tenant"


def get_tenant_for_owner(db: Session, owner_id: UUID) -> TenantModel | None:
    """Return the owner's active tenant, if they have one."""
    stmt = (
        select(TenantModel)
        .where(TenantModel.owner_id == owner_id, TenantModel.is_active.is_(True))  # noqa: E712
        .order_by(TenantModel.created_at.asc())
    )
    return db.scalar(stmt)


def get_default_tenant(db: Session) -> TenantModel:
    """Return the legacy default tenant, creating it on first use."""
    tenant = db.scalar(select(TenantModel).where(TenantModel.slug == DEFAULT_TENANT_SLUG))
    if tenant is not None:
        return tenant
    owner = db.scalar(
        select(UserModel)
        .where(UserModel.role_id == "owner", UserModel.is_active.is_(True))  # noqa: E712
        .order_by(UserModel.created_at.asc())
    )
    tenant = TenantModel(
        id=uuid4(),
        owner_id=owner.id if owner is not None else None,
        name=DEFAULT_TENANT_NAME,
        slug=DEFAULT_TENANT_SLUG,
        is_active=True,
    )
    db.add(tenant)
    db.flush()
    return tenant


def resolve_tenant_for_user(db: Session, user_id: UUID) -> TenantModel:
    """Resolve the tenant a user operates in.

    Priority: explicit ``users.tenant_id`` (set at registration or when an
    admin provisions the account), then a tenant the user owns, then the
    legacy default tenant.
    """
    user = db.get(UserModel, user_id)
    if user is not None and user.tenant_id is not None:
        assigned = db.get(TenantModel, user.tenant_id)
        if assigned is not None and assigned.is_active:
            return assigned
    tenant = get_tenant_for_owner(db, user_id)
    if tenant is not None:
        return tenant
    return get_default_tenant(db)


def create_tenant_for_user(db: Session, *, owner_id: UUID, name: str) -> TenantModel:
    """Create a tenant owned by ``owner_id`` (used by self-registration)."""
    base_slug = _slugify(name)
    slug = base_slug
    counter = 0
    while db.scalar(select(TenantModel).where(TenantModel.slug == slug)) is not None:
        counter += 1
        slug = f"{base_slug[:50]}-{counter}"
    tenant = TenantModel(
        id=uuid4(),
        owner_id=owner_id,
        name=name.strip() or "Toko Baru",
        slug=slug,
        is_active=True,
    )
    db.add(tenant)
    db.flush()
    return tenant


def is_default_tenant(tenant: TenantModel | None) -> bool:
    """Whether the tenant is the legacy default tenant."""
    return tenant is not None and tenant.slug == DEFAULT_TENANT_SLUG


def tenant_id_filter(column, tenant: TenantModel | None):  # noqa: ANN001 - SQLAlchemy column
    """SQLAlchemy filter expression scoping a column to a tenant.

    The default tenant also sees legacy rows (``tenant_id IS NULL``); every
    other tenant only sees strictly its own rows.
    """
    if tenant is None:
        return column.is_not(None) | column.is_(None)  # no-op true filter
    if is_default_tenant(tenant):
        return or_(column == tenant.id, column.is_(None))
    return column == tenant.id


def can_access_tenant(entity_tenant_id: UUID | None, tenant: TenantModel | None) -> bool:
    """Whether a row with ``entity_tenant_id`` is visible to ``tenant``."""
    if tenant is None:
        return True
    if entity_tenant_id == tenant.id:
        return True
    return entity_tenant_id is None and is_default_tenant(tenant)


def get_whatsapp_config(db: Session, tenant_id: UUID) -> TenantWhatsAppConfigModel | None:
    """Return the WhatsApp configuration row for a tenant, if any."""
    return db.scalar(
        select(TenantWhatsAppConfigModel).where(TenantWhatsAppConfigModel.tenant_id == tenant_id)
    )


def upsert_whatsapp_config(
    db: Session, tenant_id: UUID, **values: str
) -> TenantWhatsAppConfigModel:
    """Create or update the WhatsApp configuration for a tenant."""
    config = get_whatsapp_config(db, tenant_id)
    if config is None:
        config = TenantWhatsAppConfigModel(id=uuid4(), tenant_id=tenant_id, **values)
        db.add(config)
    else:
        for key, value in values.items():
            setattr(config, key, value)
    db.flush()
    return config


def find_tenant_by_phone_number_id(db: Session, phone_number_id: str) -> TenantModel | None:
    """Resolve the tenant that owns a WhatsApp phone number id (webhook routing)."""
    normalized = "".join(ch for ch in phone_number_id if ch.isdigit())
    if not normalized:
        return None
    stmt = select(TenantWhatsAppConfigModel).where(
        TenantWhatsAppConfigModel.whatsapp_phone_number_id != ""
    )
    for config in db.scalars(stmt).all():
        stored = "".join(ch for ch in config.whatsapp_phone_number_id if ch.isdigit())
        if stored == normalized:
            return db.get(TenantModel, config.tenant_id)
    return None
