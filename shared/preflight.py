"""Production configuration preflight checks.

A misconfigured deployment (demo authentication in production, an empty CORS
list, a SQLite database on a multi-instance stack, …) usually fails much later
and in a confusing way. The preflight validates the configuration *before* the
service accepts traffic and reports every problem at once.

The checks are intentionally static: they only inspect settings, never the
network, so they can run in a container healthcheck or a CI pipeline.
"""

from __future__ import annotations

from dataclasses import dataclass

from shared.config import Settings

SEVERITY_ERROR = "error"
SEVERITY_WARNING = "warning"

_DEFAULT_LOCAL_DEMO_SECRET = "orderdesk-local-demo-dev-secret-change-me"


@dataclass(frozen=True, slots=True)
class PreflightIssue:
    """A single configuration problem found by the preflight."""

    code: str
    message: str
    severity: str = SEVERITY_ERROR
    hint: str = ""

    @property
    def is_blocking(self) -> bool:
        """Whether this issue prevents a safe production start."""
        return self.severity == SEVERITY_ERROR

    def format(self) -> str:
        """Render the issue as a single human-readable line."""
        suffix = f" ({self.hint})" if self.hint else ""
        return f"[{self.severity.upper()}] {self.code}: {self.message}{suffix}"


def is_production(settings: Settings) -> bool:
    """Whether the settings describe a production deployment."""
    return settings.app_env.strip().lower() == "production"


def is_demo(settings: Settings) -> bool:
    """Whether the settings describe a demonstration deployment."""
    return settings.app_env.strip().lower() == "demo"


def validate_config(settings: Settings) -> list[PreflightIssue]:
    """Return every configuration issue found for the given settings.

    Blocking issues are only reported for production deployments; warnings are
    always reported so operators can see when a mock adapter is still active.
    """
    issues: list[PreflightIssue] = []
    production = is_production(settings)
    demo = is_demo(settings)

    auth_mode = settings.auth_mode.strip().lower()
    whatsapp_mode = settings.whatsapp_mode.strip().lower()

    if auth_mode == "local_demo" and demo:
        issues.append(
            PreflightIssue(
                code="LOCAL_DEMO_AUTH_IN_DEMO_ENV",
                message="AUTH_MODE=local_demo uses the built-in demo accounts.",
                severity=SEVERITY_WARNING,
                hint="switch to AUTH_MODE=supabase before accepting real orders",
            )
        )

    if production:
        if auth_mode == "local_demo":
            issues.append(
                PreflightIssue(
                    code="LOCAL_DEMO_AUTH_IN_PRODUCTION",
                    message="AUTH_MODE=local_demo must not be used in production.",
                    hint="set AUTH_MODE=supabase and configure SUPABASE_URL",
                )
            )
        if auth_mode == "supabase" and not settings.supabase_url.strip():
            issues.append(
                PreflightIssue(
                    code="SUPABASE_URL_MISSING",
                    message="SUPABASE_URL is required when AUTH_MODE=supabase.",
                    hint="copy the project URL from the Supabase dashboard",
                )
            )
        if settings.database_url.strip().lower().startswith("sqlite"):
            issues.append(
                PreflightIssue(
                    code="SQLITE_DATABASE_IN_PRODUCTION",
                    message="SQLite cannot be used in production.",
                    hint="point DATABASE_URL at PostgreSQL",
                )
            )
        if not settings.cors_origins_list:
            issues.append(
                PreflightIssue(
                    code="CORS_ORIGINS_EMPTY",
                    message="CORS_ORIGINS must list the public frontend origin.",
                    hint="for example https://orderdesk.example.com",
                )
            )
        if settings.app_debug:
            issues.append(
                PreflightIssue(
                    code="DEBUG_ENABLED_IN_PRODUCTION",
                    message="APP_DEBUG must be false in production.",
                    hint="set APP_DEBUG=false",
                )
            )
        if auth_mode == "local_demo" and settings.local_demo_jwt_secret == (
            _DEFAULT_LOCAL_DEMO_SECRET
        ):
            issues.append(
                PreflightIssue(
                    code="DEFAULT_LOCAL_DEMO_SECRET",
                    message="The default local demo JWT secret must be replaced.",
                    hint="set LOCAL_DEMO_JWT_SECRET to a random value",
                )
            )

    if whatsapp_mode == "cloud":
        if not settings.whatsapp_access_token.strip():
            issues.append(
                PreflightIssue(
                    code="WHATSAPP_ACCESS_TOKEN_MISSING",
                    message="WHATSAPP_ACCESS_TOKEN is required in WhatsApp cloud mode.",
                    hint="create a permanent token in the Meta developer dashboard",
                )
            )
        if not settings.whatsapp_phone_number_id.strip():
            issues.append(
                PreflightIssue(
                    code="WHATSAPP_PHONE_NUMBER_ID_MISSING",
                    message="WHATSAPP_PHONE_NUMBER_ID is required in WhatsApp cloud mode.",
                    hint="copy the phone number id of the business phone number",
                )
            )
    elif whatsapp_mode in ("web_bridge", "web-bridge", "bridge"):
        if not settings.whatsapp_bridge_url.strip():
            issues.append(
                PreflightIssue(
                    code="WHATSAPP_BRIDGE_URL_MISSING",
                    message="WHATSAPP_BRIDGE_URL is required in WhatsApp web_bridge mode.",
                    hint="for example http://bridge:8787",
                )
            )
    elif whatsapp_mode == "mock" and production:
        issues.append(
            PreflightIssue(
                code="WHATSAPP_MOCK_IN_PRODUCTION",
                message="WHATSAPP_MODE=mock never delivers messages to real customers.",
                severity=SEVERITY_WARNING,
                hint="set WHATSAPP_MODE=cloud or WHATSAPP_MODE=web_bridge",
            )
        )

    if settings.ai_provider.strip().lower() == "mock" and production:
        issues.append(
            PreflightIssue(
                code="AI_PROVIDER_MOCK_IN_PRODUCTION",
                message="AI_PROVIDER=mock uses the deterministic offline interpreter.",
                severity=SEVERITY_WARNING,
                hint="set AI_PROVIDER=nvidia_nim with AI_API_KEY for live interpretation",
            )
        )

    if settings.stt_provider.strip().lower() == "mock" and production:
        issues.append(
            PreflightIssue(
                code="STT_PROVIDER_MOCK_IN_PRODUCTION",
                message="STT_PROVIDER=mock cannot transcribe real voice notes.",
                severity=SEVERITY_WARNING,
                hint="set STT_PROVIDER=http with STT_API_KEY for live transcription",
            )
        )

    return issues


def blocking_issues(settings: Settings) -> list[PreflightIssue]:
    """Return only the issues that must block a production start."""
    return [issue for issue in validate_config(settings) if issue.is_blocking]


def format_issues(issues: list[PreflightIssue]) -> str:
    """Render a list of issues as a multi-line report."""
    return "\n".join(issue.format() for issue in issues)
