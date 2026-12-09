"""Tests for the production configuration preflight and the deployment stack.

The preflight is a static check, so it can be fully verified without a running
database or network. The stack assertions guard the compose/Caddy artefacts
against accidental regressions (a missing service or healthcheck breaks a
free-tier deployment in ways that are hard to diagnose remotely).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from shared.config import Settings  # noqa: E402
from shared.preflight import (  # noqa: E402
    SEVERITY_WARNING,
    blocking_issues,
    format_issues,
    validate_config,
)


def _settings(**overrides: object):
    """Return settings with the given overrides applied.

    The local ``.env`` file is ignored so the assertions stay deterministic on
    every workstation.
    """
    return Settings(_env_file=None, **overrides)  # type: ignore[arg-type]


def _codes(issues: list) -> set[str]:
    return {issue.code for issue in issues}


def test_production_blocks_local_demo_auth() -> None:
    """Demo authentication must never reach a production deployment."""
    issues = blocking_issues(
        _settings(
            app_env="production",
            auth_mode="local_demo",
            database_url="postgresql+psycopg://u:p@db:5432/orderdesk",
            cors_origins="https://orderdesk.example.com",
            app_debug=False,
        )
    )
    assert "LOCAL_DEMO_AUTH_IN_PRODUCTION" in _codes(issues)


def test_production_requires_supabase_url() -> None:
    """Supabase auth without a project URL cannot authenticate anybody."""
    issues = blocking_issues(
        _settings(
            app_env="production",
            auth_mode="supabase",
            supabase_url="",
            database_url="postgresql+psycopg://u:p@db:5432/orderdesk",
            cors_origins="https://orderdesk.example.com",
        )
    )
    assert "SUPABASE_URL_MISSING" in _codes(issues)


def test_production_blocks_sqlite_and_debug_and_empty_cors() -> None:
    """SQLite, debug mode, and an empty CORS list are all unsafe in production."""
    issues = blocking_issues(
        _settings(
            app_env="production",
            auth_mode="supabase",
            supabase_url="https://project.supabase.co",
            database_url="sqlite:///./orderdesk.db",
            cors_origins="",
            app_debug=True,
        )
    )
    codes = _codes(issues)
    assert "SQLITE_DATABASE_IN_PRODUCTION" in codes
    assert "CORS_ORIGINS_EMPTY" in codes
    assert "DEBUG_ENABLED_IN_PRODUCTION" in codes


def test_demo_environment_allows_local_demo_auth_with_a_warning() -> None:
    """A demo deployment may use the built-in accounts, but must warn loudly."""
    issues = validate_config(
        _settings(
            app_env="demo",
            auth_mode="local_demo",
            database_url="postgresql+psycopg://u:p@db:5432/orderdesk",
            cors_origins="https://demo.example.com",
        )
    )
    assert not any(issue.is_blocking for issue in issues)
    assert "LOCAL_DEMO_AUTH_IN_DEMO_ENV" in _codes(issues)


def test_cloud_whatsapp_requires_credentials() -> None:
    """Cloud mode without a token or phone number id is a blocking error."""
    issues = blocking_issues(
        _settings(
            app_env="demo",
            auth_mode="local_demo",
            whatsapp_mode="cloud",
            whatsapp_access_token="",
            whatsapp_phone_number_id="",
        )
    )
    codes = _codes(issues)
    assert "WHATSAPP_ACCESS_TOKEN_MISSING" in codes
    assert "WHATSAPP_PHONE_NUMBER_ID_MISSING" in codes


def test_web_bridge_mode_requires_a_bridge_url() -> None:
    """The bridge transport cannot work without an address."""
    issues = blocking_issues(
        _settings(
            app_env="demo",
            auth_mode="local_demo",
            whatsapp_mode="web_bridge",
            whatsapp_bridge_url="",
        )
    )
    assert "WHATSAPP_BRIDGE_URL_MISSING" in _codes(issues)


def test_mock_adapters_only_warn_in_production() -> None:
    """Mock adapters are a deployment smell, not a hard failure."""
    issues = validate_config(
        _settings(
            app_env="production",
            auth_mode="supabase",
            supabase_url="https://project.supabase.co",
            database_url="postgresql+psycopg://u:p@db:5432/orderdesk",
            cors_origins="https://orderdesk.example.com",
            whatsapp_mode="mock",
            ai_provider="mock",
            stt_provider="mock",
        )
    )
    warnings = {issue.code for issue in issues if issue.severity == SEVERITY_WARNING}
    assert "WHATSAPP_MOCK_IN_PRODUCTION" in warnings
    assert "AI_PROVIDER_MOCK_IN_PRODUCTION" in warnings
    assert "STT_PROVIDER_MOCK_IN_PRODUCTION" in warnings
    assert not any(issue.is_blocking for issue in issues)


def test_development_environment_has_no_blocking_issues() -> None:
    """The default development configuration must always start."""
    issues = blocking_issues(_settings())
    assert issues == []


def test_issue_formatting_is_human_readable() -> None:
    """Issues render with a severity marker and a remediation hint."""
    issues = validate_config(
        _settings(app_env="production", auth_mode="local_demo", database_url="postgresql://x")
    )
    rendered = format_issues(issues)
    assert "[ERROR]" in rendered
    assert "LOCAL_DEMO_AUTH_IN_PRODUCTION" in rendered


def test_preflight_cli_reports_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    """The CLI exits non-zero when the configuration cannot be served."""
    from scripts import preflight as preflight_module

    monkeypatch.setattr(
        preflight_module,
        "get_settings",
        lambda: _settings(
            app_env="production",
            auth_mode="local_demo",
            database_url="postgresql+psycopg://u:p@db:5432/orderdesk",
            cors_origins="https://orderdesk.example.com",
        ),
    )
    assert preflight_module.main([]) == 1


def test_preflight_cli_json_output(monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    """The CLI can emit a machine-readable report."""
    from scripts import preflight as preflight_module

    monkeypatch.setattr(
        preflight_module,
        "get_settings",
        lambda: _settings(
            app_env="production",
            auth_mode="local_demo",
            database_url="postgresql+psycopg://u:p@db:5432/orderdesk",
            cors_origins="https://orderdesk.example.com",
        ),
    )
    assert preflight_module.main(["--json"]) == 1
    payload = yaml.safe_load(capsys.readouterr().out)
    assert payload["ok"] is False
    assert payload["errors"]


# --------------------------------------------------------------------------- stack


@pytest.fixture(scope="module")
def compose() -> dict:
    """Parsed docker-compose definition."""
    return yaml.safe_load((REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8"))


def test_compose_defines_every_runtime_service(compose: dict) -> None:
    """All runtime services of the product are part of the stack."""
    services = compose["services"]
    for name in ("api", "worker", "scheduler", "frontend", "migrate", "redis", "postgres"):
        assert name in services, f"missing service: {name}"


def test_compose_runs_migrations_before_the_application_services(compose: dict) -> None:
    """The API and the worker must not start before the schema exists."""
    services = compose["services"]
    for name in ("api", "worker", "scheduler"):
        depends = services[name]["depends_on"]
        assert "migrate" in depends
        assert depends["migrate"]["condition"] == "service_completed_successfully"


def test_compose_defines_healthchecks(compose: dict) -> None:
    """Every long-running service exposes a healthcheck."""
    services = compose["services"]
    for name in ("api", "worker", "scheduler", "frontend"):
        assert "healthcheck" in services[name], f"missing healthcheck: {name}"


def test_optional_services_are_profiled(compose: dict) -> None:
    """The bridge and the reverse proxy are opt-in so the default stack stays small."""
    services = compose["services"]
    assert services["bridge"]["profiles"] == ["whatsapp-bridge"]
    assert services["caddy"]["profiles"] == ["vps"]


def test_caddyfile_routes_api_and_frontend() -> None:
    """The reverse proxy must forward API calls to the backend and the rest to Next.js."""
    caddyfile = (REPO_ROOT / "deploy" / "caddy" / "Caddyfile").read_text(encoding="utf-8")
    assert "reverse_proxy {$API_UPSTREAM:api:8000}" in caddyfile
    assert "reverse_proxy {$FRONTEND_UPSTREAM:frontend:3000}" in caddyfile
    assert "/webhooks/whatsapp" in caddyfile


def test_migration_runner_is_packaged_in_the_api_image() -> None:
    """The API image must contain the SQL migrations used by the migrate service."""
    dockerfile = (REPO_ROOT / "apps" / "api" / "Dockerfile").read_text(encoding="utf-8")
    assert "COPY supabase ./supabase" in dockerfile
    assert "COPY scripts ./scripts" in dockerfile


def test_scheduler_image_exists() -> None:
    """The Celery Beat scheduler has its own production image."""
    assert (REPO_ROOT / "apps" / "scheduler" / "Dockerfile").exists()
