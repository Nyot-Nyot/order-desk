"""Request/response schemas for the Meta Embedded Signup endpoints."""

from pydantic import BaseModel, Field


class MetaSignupConfigOut(BaseModel):
    """Public (non-secret) Embedded Signup configuration for the dashboard."""

    enabled: bool
    app_id: str | None = None
    config_id: str | None = None
    graph_api_version: str


class EmbeddedSignupRequest(BaseModel):
    """Payload returned by Meta's Embedded Signup dialog response handler."""

    code: str = Field(min_length=1)
    waba_id: str | None = None


class EmbeddedSignupOut(BaseModel):
    """Result of a successful Embedded Signup exchange."""

    phone_number_id: str
    display_phone_number: str | None = None
    waba_id: str
    waba_name: str | None = None