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
    api_v1_prefix: str = "/api/v1"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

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

    # Sales Order Gateway (internal database or external ERP webhook)
    sales_order_gateway_mode: str = "internal"  # "internal" | "webhook"
    sales_order_webhook_url: str = ""
    sales_order_webhook_secret: str = ""
    sales_order_webhook_timeout_seconds: float = 10.0

    # WhatsApp Business Platform
    whatsapp_mode: str = "mock"
    whatsapp_verify_token: str = "orderdesk-verify-token"
    whatsapp_access_token: str = ""
    whatsapp_app_secret: str = ""
    whatsapp_phone_number_id: str = ""
    whatsapp_api_version: str = "v21.0"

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


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
