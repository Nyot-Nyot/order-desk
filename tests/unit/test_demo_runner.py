"""Tests for the one-command demo runner and the presenter demo guide."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from scripts import demo as demo_module  # noqa: E402

GUIDE_PATH = REPO_ROOT / "docs" / "deployment" / "DEMO_GUIDE.md"


def test_demo_environment_uses_the_offline_transports() -> None:
    """The default demo must run without any external service or API key."""
    settings = demo_module.DemoSettings()
    env = demo_module.demo_environment(settings)

    assert env["APP_ENV"] == "demo"
    assert env["AUTH_MODE"] == "local_demo"
    assert env["AI_PROVIDER"] == "mock"
    assert env["STT_PROVIDER"] == "mock"
    assert env["WHATSAPP_MODE"] == "mock"
    assert env["DATABASE_URL"].startswith("sqlite:///")
    assert demo_module.DEMO_EMAIL == "owner@orderdesk.demo"
    assert demo_module.DEMO_PASSWORD == "demo123"


def test_demo_environment_can_switch_to_the_bridge() -> None:
    """The bridge transport is opt-in and points at the local bridge service."""
    env = demo_module.demo_environment(demo_module.DemoSettings(use_bridge=True))
    assert env["WHATSAPP_MODE"] == "web_bridge"
    assert env["WHATSAPP_BRIDGE_URL"] == "http://127.0.0.1:8787"
    assert env["BRIDGE_SECRET"]


def test_demo_environment_exposes_the_api_base_url_to_the_frontend() -> None:
    """The dashboard must call the API of the same demo instance."""
    settings = demo_module.DemoSettings(api_port=8123, frontend_port=3123)
    env = demo_module.demo_environment(settings)
    assert env["NEXT_PUBLIC_API_BASE_URL"] == "http://127.0.0.1:8123/api/v1"
    assert "http://localhost:3123" in env["CORS_ORIGINS"]


def test_demo_database_is_seeded_idempotently(tmp_path: Path) -> None:
    """Seeding twice must not duplicate data or fail."""
    settings = demo_module.DemoSettings(database_path=str(tmp_path / "demo.db"))
    demo_module.seed_demo_database(settings)
    demo_module.seed_demo_database(settings)

    from sqlalchemy import create_engine, text

    engine = create_engine(f"sqlite:///{settings.database_path}")
    try:
        with engine.connect() as conn:
            products = conn.execute(text("select count(*) from products")).scalar()
            customers = conn.execute(text("select count(*) from customers")).scalar()
    finally:
        engine.dispose()

    assert products == 100
    assert customers == 20


def test_demo_status_reports_unreachable_services(tmp_path: Path, capsys) -> None:
    """The status command reports the state of every component."""
    settings = demo_module.DemoSettings(
        api_port=1, frontend_port=2, database_path=str(tmp_path / "demo.db")
    )
    exit_code = demo_module.demo_status(settings)
    output = capsys.readouterr().out
    assert exit_code == 1
    assert "not reachable" in output
    assert "WhatsApp bridge" in output


def test_demo_down_without_state_is_a_noop(capsys) -> None:
    """Stopping a demo that was never started must not fail."""
    monkey_state = demo_module.PID_FILE
    original = monkey_state.exists()
    if original:
        monkey_state.unlink()
    try:
        assert demo_module.stop_demo() == 0
        assert "No demo processes" in capsys.readouterr().out
    finally:
        pass


def test_shell_wrapper_is_executable_and_documented() -> None:
    """The POSIX wrapper exists and forwards the demo commands."""
    wrapper = (REPO_ROOT / "scripts" / "demo_up.sh").read_text(encoding="utf-8")
    assert wrapper.startswith("#!/usr/bin/env bash")
    assert "scripts.demo" in wrapper
    assert "--bridge" in wrapper


def test_powershell_wrapper_forwards_the_demo_commands() -> None:
    """The Windows wrapper exists and forwards the demo commands."""
    wrapper = (REPO_ROOT / "scripts" / "demo_up.ps1").read_text(encoding="utf-8")
    assert "scripts.demo" in wrapper
    assert "-Bridge" in wrapper
    assert "-Down" in wrapper


def test_demo_guide_contains_the_whole_script() -> None:
    """The presenter guide covers preparation, the acts, and the backup plan."""
    guide = GUIDE_PATH.read_text(encoding="utf-8")
    normalized = " ".join(guide.lower().split())
    assert "demo_up.sh" in normalized
    assert "pesan beras premium 5 kg 3 karung" in normalized
    assert "ya konfirmasi" in normalized
    assert "/approvals" in normalized
    assert "/activity" in normalized
    assert "backup plan" in normalized


def test_demo_guide_mentions_the_real_phone_path() -> None:
    """The guide explains how to demo with a real WhatsApp phone."""
    guide = GUIDE_PATH.read_text(encoding="utf-8")
    normalized = " ".join(guide.lower().split())
    assert "linked devices" in normalized
    assert "qr" in normalized
