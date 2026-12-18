"""Application configuration loaded from environment variables."""

from decimal import Decimal
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for OrderDesk backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "OrderDesk"
    app_env: str = "development"
    app_debug: bool = False
    auto_seed_demo: bool = False
    api_v1_prefix: str = "/api/v1"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    # Optional regex for wildcard CORS origins (e.g. Vercel preview deployments).
    # Starlette matches allow_origins exactly; patterns need this separate knob.
    cors_origin_regex: str = ""

    # Database
    database_url: str = "sqlite:///./orderdesk_dev.db"

    # Auth & Supabase Storage
    auth_mode: str = "supabase"
    local_demo_jwt_secret: str = "orderdesk-local-demo-dev-secret-change-me"
    local_demo_password: str = "demo123"
    supabase_url: str = ""
    supabase_publishable_key: str = ""
    supabase_secret_key: str = ""
    supabase_jwt_audience: str = "authenticated"
    supabase_jwt_secret: str = ""
    supabase_storage_bucket: str = "orderdesk-media"

    # Queue
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    # Inventory & Policy
    inventory_max_age_minutes: int = 1440
    quotation_validity_hours: int = 48
    auto_approve_max_total: Decimal = Decimal("5000000.00")

    # UI Design System (Libadwaita / GNOME GTK4 inspired)
    # 60:30:10 color principle: 60% neutral, 30% secondary neutral, 10% accent (hijau toko)
    ui_primary_color: str = "#2E7D32"  # Hijau toko - primary accent
    ui_primary_light: str = "#E8F5E9"  # Light tint for backgrounds
    ui_neutral_bg: str = "#FAFAFA"     # 60% - Primary background
    ui_neutral_surface: str = "#FFFFFF"  # Card surface
    ui_neutral_border: str = "#E5E5E5"   # 6-10% opacity border
    ui_neutral_text: str = "#333333"     # Primary text
    ui_neutral_text_secondary: str = "#7A7A7A"  # Secondary text
    ui_neutral_text_muted: str = "#A8A8A8"  # Muted text
    ui_border_radius_sm: str = "8px"     # Controls
    ui_border_radius_md: str = "12px"    # Cards
    ui_border_radius_lg: str = "16px"    # Panels
    ui_spacing_unit: str = "4px"         # Base grid unit

    # Sales Order Gateway (internal database or external ERP webhook)
    sales_order_gateway_mode: str = "internal"  # "internal" | "webhook"
    sales_order_webhook_url: str = ""
    sales_order_webhook_secret: str = ""
    sales_order_webhook_timeout_seconds: float = 10.0

    # WhatsApp Business Platform
    whatsapp_mode: str = "mock"  # "mock" | "cloud" | "web_bridge"
    whatsapp_verify_token: str = "orderdesk-verify-token"
    whatsapp_access_token: str = ""
    whatsapp_app_secret: str = ""
    whatsapp_phone_number_id: str = ""
    whatsapp_api_version: str = "v21.0"
    whatsapp_graph_api_base_url: str = "https://graph.facebook.com"
    whatsapp_timeout_seconds: float = 15.0
    # Customer service window (Meta allows free-form replies only within this period).
    whatsapp_customer_service_window_hours: int = 24
    # Approved message templates used once the customer service window expired.
    whatsapp_template_clarification: str = ""
    whatsapp_template_quotation: str = ""
    whatsapp_template_default_language: str = "id"
    # Comma-separated E.164 numbers allowed to interact in demo mode (empty = all).
    whatsapp_demo_allowed_numbers: str = ""
    # Comma-separated numbers that never receive the ambiguous-order clarification
    # nudge (owner/test phones). Matching ignores "+" and formatting.
    whatsapp_nudge_exclude_numbers: str = ""
    # WhatsApp Web bridge (zero-cost demo path, no Meta approval required)
    whatsapp_bridge_url: str = "http://localhost:8787"
    whatsapp_bridge_secret: str = ""
    whatsapp_bridge_timeout_seconds: float = 20.0

    # Meta Embedded Signup (official WhatsApp Cloud API onboarding, Phase 19)
    meta_app_id: str = ""
    meta_app_secret: str = ""
    meta_embedded_signup_config_id: str = ""
    meta_graph_api_version: str = "v21.0"
    meta_graph_api_base_url: str = "https://graph.facebook.com"

    # AI Provider
    ai_provider: str = "mock"
    ai_api_key: str = ""
    ai_base_url: str = "https://integrate.api.nvidia.com/v1"
    ai_model: str = "nvidia/nemotron-3.5-lightning-30b-a3b"
    ai_timeout_seconds: float = 30.0
    ai_max_schema_retries: int = 2

    # Speech-to-Text (WhatsApp voice notes)
    stt_provider: str = "mock"  # "mock" | "http"
    stt_api_key: str = ""
    stt_base_url: str = "https://integrate.api.nvidia.com/v1"
    stt_model: str = "nvidia/whisper-large-v3"
    stt_language: str = "id"
    stt_timeout_seconds: float = 30.0

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def whatsapp_demo_allowed_numbers_list(self) -> list[str]:
        """Parse comma-separated WhatsApp numbers allowed to interact in demo mode."""
        return [
            number.strip()
            for number in self.whatsapp_demo_allowed_numbers.split(",")
            if number.strip()
        ]

    @property
    def whatsapp_nudge_exclude_numbers_list(self) -> list[str]:
        """Parse numbers that never receive the ambiguous-order clarification nudge."""
        return [
            number.strip()
            for number in self.whatsapp_nudge_exclude_numbers.split(",")
            if number.strip()
        ]

    @property
    def whatsapp_uses_cloud_api(self) -> bool:
        """Whether the official Meta WhatsApp Cloud API is the active transport."""
        return self.whatsapp_mode.strip().lower() == "cloud"

    @property
    def whatsapp_uses_web_bridge(self) -> bool:
        """Whether the zero-cost WhatsApp Web bridge is the active transport."""
        return self.whatsapp_mode.strip().lower() in ("web_bridge", "web-bridge", "bridge")

    @property
    def meta_embedded_signup_enabled(self) -> bool:
        """Whether Meta Embedded Signup is fully configured for this deployment."""
        return bool(
            self.meta_app_id.strip()
            and self.meta_app_secret.strip()
            and self.meta_embedded_signup_config_id.strip()
        )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
