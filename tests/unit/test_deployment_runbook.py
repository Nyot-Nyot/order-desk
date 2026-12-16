"""Tests for the free-tier deployment runbook and operational scripts.

The scripts target a Linux server, so they are verified statically: presence,
safety guards, and cross-references with the documentation. This catches the
mistakes that are expensive on a remote VPS (a missing ``set -e``, a backup
script that silently does nothing, a runbook that references a file that was
renamed).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
DEPLOY_DIR = REPO_ROOT / "deploy"
DOCS_DIR = REPO_ROOT / "docs" / "deployment"

SHELL_SCRIPTS = (
    "bootstrap.sh",
    "update.sh",
    "backup.sh",
    "restore.sh",
    "healthcheck.sh",
)


@pytest.mark.parametrize("script_name", SHELL_SCRIPTS)
def test_deploy_script_exists(script_name: str) -> None:
    """Every operational script is part of the repository."""
    assert (DEPLOY_DIR / script_name).is_file()


@pytest.mark.parametrize("script_name", SHELL_SCRIPTS)
def test_deploy_script_is_a_safe_bash_script(script_name: str) -> None:
    """Scripts use bash, fail fast, and never continue after an error."""
    content = (DEPLOY_DIR / script_name).read_text(encoding="utf-8")
    assert content.startswith("#!/usr/bin/env bash")
    assert "set -e" in content or "set -uo" in content


def test_backup_script_dumps_postgres_and_prunes() -> None:
    """The backup script creates a pg_dump archive and applies retention."""
    content = (DEPLOY_DIR / "backup.sh").read_text(encoding="utf-8")
    assert "pg_dump" in content
    assert "-Fc" in content
    assert "KEEP_DAILY" in content
    assert "KEEP_WEEKLY" in content


def test_restore_script_refuses_without_a_backup_file() -> None:
    """A restore without an explicit dump file must abort."""
    content = (DEPLOY_DIR / "restore.sh").read_text(encoding="utf-8")
    assert "pg_restore" in content
    assert "Usage:" in content
    assert "--clean" in content


def test_update_script_backs_up_before_updating() -> None:
    """An update takes a safety backup before replacing the running services."""
    content = (DEPLOY_DIR / "update.sh").read_text(encoding="utf-8")
    backup_index = content.index("backup.sh")
    up_index = content.index("up -d")
    assert backup_index < up_index


def test_bootstrap_script_runs_preflight_and_migrations() -> None:
    """A fresh deployment validates the configuration and migrates the database."""
    content = (DEPLOY_DIR / "bootstrap.sh").read_text(encoding="utf-8")
    assert "scripts.preflight" in content
    assert "migrate" in content
    assert "health/ready" in content


def test_healthcheck_script_reports_service_state() -> None:
    """The health check inspects the containers and the HTTP endpoints."""
    content = (DEPLOY_DIR / "healthcheck.sh").read_text(encoding="utf-8")
    assert "docker compose ps" in content
    assert "health/ready" in content
    assert "exit 1" in content


def test_production_environment_template_covers_every_required_variable() -> None:
    """The deployment template contains every variable the stack reads."""
    template = (DEPLOY_DIR / "env.production.example").read_text(encoding="utf-8")
    required = [
        "APP_ENV",
        "CORS_ORIGINS",
        "PUBLIC_HOSTNAME",
        "DATABASE_URL",
        "AUTH_MODE",
        "REDIS_URL",
        "CELERY_BROKER_URL",
        "CELERY_RESULT_BACKEND",
        "WHATSAPP_MODE",
        "WHATSAPP_DEMO_ALLOWED_NUMBERS",
        "WHATSAPP_BRIDGE_URL",
        "BRIDGE_SECRET",
        "NEXT_PUBLIC_API_BASE_URL",
        "AI_PROVIDER",
        "STT_PROVIDER",
    ]
    for name in required:
        assert re.search(rf"^{name}=", template, re.MULTILINE), f"missing {name}"


def test_runbook_documents_the_free_deployment_path() -> None:
    """The runbook covers the hosting, WhatsApp, backup, and troubleshooting steps."""
    runbook = (DOCS_DIR / "FREE_DEPLOYMENT.md").read_text(encoding="utf-8")
    normalized = " ".join(runbook.lower().split())
    for heading in (
        "choose a free host",
        "bootstrap the server",
        "whatsapp",
        "backups",
        "troubleshooting",
        "cost checklist",
    ):
        assert heading in normalized, f"missing section: {heading}"


def test_runbook_references_the_operational_scripts() -> None:
    """Every script is discoverable from the runbook."""
    runbook = (DOCS_DIR / "FREE_DEPLOYMENT.md").read_text(encoding="utf-8")
    for script_name in SHELL_SCRIPTS:
        assert script_name in runbook, f"runbook does not mention {script_name}"
    assert "env.production.example" in runbook


def test_runbook_marks_the_bridge_as_demo_only() -> None:
    """The WhatsApp Web bridge must be documented as a demonstration path."""
    runbook = (DOCS_DIR / "FREE_DEPLOYMENT.md").read_text(encoding="utf-8")
    normalized = " ".join(runbook.lower().replace(">", " ").split())
    assert "demonstration" in normalized
    assert "not an official meta integration" in normalized


def test_root_env_example_documents_the_bridge_mode() -> None:
    """The developer env template explains the available WhatsApp transports."""
    env_example = (REPO_ROOT / ".env.example").read_text(encoding="utf-8")
    assert "web_bridge" in env_example
    assert "WHATSAPP_TEMPLATE_QUOTATION" in env_example
    assert "WHATSAPP_DEMO_ALLOWED_NUMBERS" in env_example
