"""Application configuration loaded from environment variables."""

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

    # Database
    database_url: str = "sqlite:///./orderdesk_dev.db"

    # Supabase Auth & Storage
    supabase_url: str = ""
    supabase_publishable_key: str = ""
    supabase_secret_key: str = ""
    supabase_jwt_audience: str = "authenticated"
    supabase_jwt_secret: str = ""
    supabase_storage_bucket: str = "orderdesk-media"

    # Queue
    redis_url: str = "redis://localhost:6379/0"

    # Inventory
    inventory_max_age_minutes: int = 1440


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
