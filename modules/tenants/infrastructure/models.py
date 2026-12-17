"""Tenants ORM models: business tenants and their WhatsApp configurations."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import Boolean, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from shared.database.base import Base, utc_now


class TenantModel(Base):
    """A business tenant (toko) owned by a dashboard user."""

    __tablename__ = "tenants"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    owner_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str | None] = mapped_column(String(100), unique=True, nullable=True, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    onboarding_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )


class TenantWhatsAppConfigModel(Base):
    """Per-tenant WhatsApp transport configuration (Cloud API or web bridge)."""

    __tablename__ = "tenant_whatsapp_configs"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    whatsapp_mode: Mapped[str] = mapped_column(String(32), default="mock", nullable=False)
    whatsapp_access_token: Mapped[str] = mapped_column(Text, default="", nullable=False)
    whatsapp_phone_number_id: Mapped[str] = mapped_column(
        String(100), default="", nullable=False, index=True
    )
    whatsapp_app_secret: Mapped[str] = mapped_column(Text, default="", nullable=False)
    whatsapp_verify_token: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    bridge_url: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    bridge_secret: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )
