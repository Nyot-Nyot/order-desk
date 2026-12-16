"""Integration tests for Demo Booth endpoints (system status, simulator, safe reset)."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from shared.config import Settings, get_settings
from shared.security.rbac import Role
from tests.conftest import FakeAuthGateway, seed_user


def test_demo_booth_system_status_simulate_message_and_reset(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    """Dashboard exposes system status, simulates WA orders cleanly, and resets demo state."""
    from scripts.seed_demo import seed_demo_data

    seed_demo_data(db_session)
    _, owner_token = seed_user(
        db_session,
        fake_auth,
        email="booth-owner@orderdesk.test",
        role=Role.OWNER,
    )
    _, staff_token = seed_user(
        db_session,
        fake_auth,
        email="booth-staff@orderdesk.test",
        role=Role.STAFF,
    )
    owner_headers = {"Authorization": f"Bearer {owner_token}"}
    staff_headers = {"Authorization": f"Bearer {staff_token}"}

    status_res = client.get("/api/v1/dashboard/system-status", headers=staff_headers)
    assert status_res.status_code == 200
    status_data = status_res.json()["data"]
    assert status_data["database"] == "ok"
    assert status_data["demo_booth_enabled"] is True

    sim_res = client.post(
        "/api/v1/dashboard/demo/simulate-message",
        headers=staff_headers,
        json={
            "sender_number": "+6281234567890",
            "text": "Pesan Beras Premium 5 kg 2 karung",
        },
    )
    assert sim_res.status_code == 200
    sim_data = sim_res.json()["data"]
    assert sim_data["processed_messages"] == 1
    assert len(sim_data["order_task_ids"]) == 1
    assert sim_data["conversation_id"] is not None
    assert len(sim_data["reply_texts"]) >= 1
    assert "Beras Premium 5 kg" in sim_data["reply_texts"][0]

    # Staff cannot run full demo reset (requires MANAGE_AUTOMATION_POLICIES)
    staff_reset = client.post("/api/v1/dashboard/demo/reset", headers=staff_headers)
    assert staff_reset.status_code == 403

    owner_reset = client.post("/api/v1/dashboard/demo/reset", headers=owner_headers)
    assert owner_reset.status_code == 200
    reset_data = owner_reset.json()["data"]
    assert reset_data["products"] == 100
    assert reset_data["customers"] == 20
    assert reset_data["order_tasks"] >= 1


def test_demo_reset_refreshes_stale_inventory_snapshots(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    """Resetting demo data refreshes aged stock timestamps so happy-path quotes cleanly."""
    from datetime import UTC, datetime, timedelta

    from modules.inventory.infrastructure.models import InventoryRecordModel
    from scripts.seed_demo import seed_demo_data

    seed_demo_data(db_session)
    db_session.query(InventoryRecordModel).update(
        {"recorded_at": datetime.now(UTC) - timedelta(hours=72)}
    )
    db_session.commit()

    _, owner_token = seed_user(
        db_session,
        fake_auth,
        email="stale-reset@orderdesk.test",
        role=Role.OWNER,
    )
    headers = {"Authorization": f"Bearer {owner_token}"}

    reset_res = client.post("/api/v1/dashboard/demo/reset", headers=headers)
    assert reset_res.status_code == 200

    sim_res = client.post(
        "/api/v1/dashboard/demo/simulate-message",
        headers=headers,
        json={
            "sender_number": "+6281234567890",
            "text": "Halo, pesan Beras Premium 5 kg 3 karung dan Minyak Goreng 1 L 2 dus",
        },
    )
    assert sim_res.status_code == 200
    replies = sim_res.json()["data"]["reply_texts"]
    assert len(replies) == 1
    assert "Rp " in replies[0]
    assert "BR001" not in replies[0]
    assert "ORD-TASK" not in replies[0]


def test_seed_demo_handles_naive_sqlite_recorded_at(db_session: Session) -> None:
    """Re-seeding handles naive datetime values returned by SQLite inventory rows."""
    from datetime import UTC, datetime, timedelta

    from modules.inventory.infrastructure.models import InventoryRecordModel
    from scripts.seed_demo import seed_demo_data

    seed_demo_data(db_session)
    naive_old = (datetime.now(UTC) - timedelta(hours=72)).replace(tzinfo=None)
    db_session.query(InventoryRecordModel).update({"recorded_at": naive_old})
    db_session.commit()

    summary = seed_demo_data(db_session)
    assert summary.inventory_records == 100


def test_demo_endpoints_blocked_in_production(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    """Demo simulation and reset must return 403 when APP_ENV is production."""
    _, owner_token = seed_user(
        db_session,
        fake_auth,
        email="prod-owner@orderdesk.test",
        role=Role.OWNER,
    )
    headers = {"Authorization": f"Bearer {owner_token}"}

    prod_settings = Settings(app_env="production", database_url="sqlite:///./unused.db")
    client.app.dependency_overrides[get_settings] = lambda: prod_settings  # type: ignore[attr-defined]
    try:
        sim_res = client.post(
            "/api/v1/dashboard/demo/simulate-message",
            headers=headers,
            json={"sender_number": "+6281234567890", "text": "Pesan 1 karung beras"},
        )
        assert sim_res.status_code == 403

        reset_res = client.post("/api/v1/dashboard/demo/reset", headers=headers)
        assert reset_res.status_code == 403
    finally:
        client.app.dependency_overrides.pop(get_settings, None)  # type: ignore[attr-defined]


def test_auto_seed_demo_bootstraps_empty_sqlite(tmp_path) -> None:  # type: ignore[no-untyped-def]
    """create_app with auto_seed_demo=True seeds an empty SQLite DB for serverless cold starts."""
    from apps.api.main import create_app
    from shared.database import session as db_session_module

    db_file = tmp_path / "coldstart_demo.db"
    cold_settings = Settings(
        app_env="demo",
        auth_mode="local_demo",
        auto_seed_demo=True,
        database_url=f"sqlite:///{db_file.as_posix()}",
    )
    prev_engine = db_session_module._engine
    prev_factory = db_session_module._session_factory
    db_session_module._engine = None
    db_session_module._session_factory = None
    try:
        cold_app = create_app(cold_settings)
        with TestClient(cold_app) as cold_client:
            ready = cold_client.get("/health/ready")
            assert ready.status_code == 200
            assert ready.json()["data"]["database"] == "ok"
    finally:
        if db_session_module._engine is not None:
            db_session_module._engine.dispose()
        db_session_module._engine = prev_engine
        db_session_module._session_factory = prev_factory


def test_normalize_database_url_uses_psycopg_v3() -> None:
    """postgres:// and postgresql:// URLs are normalized to psycopg3 SQLAlchemy driver."""
    from shared.database.session import _normalize_database_url

    assert (
        _normalize_database_url("postgres://user:pass@host/db?sslmode=require")
        == "postgresql+psycopg://user:pass@host/db?sslmode=require"
    )
    assert (
        _normalize_database_url("postgresql://user:pass@host/db")
        == "postgresql+psycopg://user:pass@host/db"
    )
    assert _normalize_database_url("sqlite:///./orderdesk.db") == "sqlite:///./orderdesk.db"


def test_whatsapp_live_status_update_and_qr_rbac(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
    monkeypatch,  # type: ignore[no-untyped-def]
) -> None:
    """Owner/manager can configure demo WhatsApp bridge and view QR; staff sees status only."""
    import httpx

    _, owner_token = seed_user(
        db_session,
        fake_auth,
        email="wa-owner@orderdesk.test",
        role=Role.OWNER,
    )
    _, staff_token = seed_user(
        db_session,
        fake_auth,
        email="wa-staff@orderdesk.test",
        role=Role.STAFF,
    )
    owner_headers = {"Authorization": f"Bearer {owner_token}"}
    staff_headers = {"Authorization": f"Bearer {staff_token}"}

    def _fake_get(url: str, *, headers: dict | None = None, timeout: float):
        assert headers == {"X-Bridge-Secret": "my-demo-secret"}
        if url.endswith("/health"):
            return httpx.Response(
                200,
                json={
                    "status": "awaiting_pairing",
                    "connected": False,
                    "phone": None,
                    "has_qr": True,
                },
                request=httpx.Request("GET", url),
            )
        return httpx.Response(
            200,
            json={"qr": "raw-qr-token", "data_url": "data:image/png;base64,QR"},
            request=httpx.Request("GET", url),
        )

    monkeypatch.setattr(httpx, "get", _fake_get)

    # Staff cannot update runtime bridge configuration
    forbidden = client.put(
        "/api/v1/dashboard/whatsapp-live",
        headers=staff_headers,
        json={
            "whatsapp_mode": "web_bridge",
            "bridge_url": "https://demo-bridge.trycloudflare.com",
            "bridge_secret": "my-demo-secret",
        },
    )
    assert forbidden.status_code == 403

    updated = client.put(
        "/api/v1/dashboard/whatsapp-live",
        headers=owner_headers,
        json={
            "whatsapp_mode": "web_bridge",
            "bridge_url": "https://demo-bridge.trycloudflare.com",
            "bridge_secret": "my-demo-secret",
        },
    )
    assert updated.status_code == 200
    data = updated.json()["data"]
    assert data["whatsapp_mode"] == "web_bridge"
    assert data["bridge_reachable"] is True
    assert data["has_bridge_secret"] is True
    assert data["qr_data_url"] == "data:image/png;base64,QR"

    # Staff can read live status, but QR pairing data stays restricted to managers/owners
    staff_get = client.get("/api/v1/dashboard/whatsapp-live", headers=staff_headers)
    assert staff_get.status_code == 200
    assert staff_get.json()["data"]["qr_data_url"] is None
    assert staff_get.json()["data"]["whatsapp_mode"] == "web_bridge"


def test_whatsapp_live_status_friendly_bridge_errors(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
    monkeypatch,  # type: ignore[no-untyped-def]
) -> None:
    """Unreachable bridge URLs surface actionable Indonesian messages, not raw errnos.

    Regression (16 Dec 2026 booth dry-run): the public Vercel backend was left
    with ``bridge_url=http://localhost:8787`` and the dashboard showed a raw
    ``[Errno 111] Connection refused``; a dead trycloudflare hostname showed
    ``[Errno 16]``. Both must explain the tunnel fix instead.
    """
    import httpx

    _, owner_token = seed_user(
        db_session,
        fake_auth,
        email="wa-friendly@orderdesk.test",
        role=Role.OWNER,
    )
    headers = {"Authorization": f"Bearer {owner_token}"}
    current_error: dict[str, str] = {"message": "[Errno 111] Connection refused"}

    def _raising_get(url: str, *, headers: dict | None = None, timeout: float):
        raise httpx.ConnectError(
            current_error["message"],
            request=httpx.Request("GET", url),
        )

    monkeypatch.setattr(httpx, "get", _raising_get)

    localhost_resp = client.put(
        "/api/v1/dashboard/whatsapp-live",
        headers=headers,
        json={
            "whatsapp_mode": "web_bridge",
            "bridge_url": "http://localhost:8787",
            "bridge_secret": "demo-secret",
        },
    )
    assert localhost_resp.status_code == 200, localhost_resp.text
    localhost_error = localhost_resp.json()["data"]["last_error"]
    assert "localhost" in localhost_error
    assert "Errno 111" not in localhost_error

    current_error["message"] = "[Errno 16] Device or resource busy"
    tunnel_resp = client.put(
        "/api/v1/dashboard/whatsapp-live",
        headers=headers,
        json={
            "whatsapp_mode": "web_bridge",
            "bridge_url": "https://dead-tunnel.trycloudflare.com",
        },
    )
    assert tunnel_resp.status_code == 200, tunnel_resp.text
    tunnel_error = tunnel_resp.json()["data"]["last_error"]
    assert "tidak ter-resolve" in tunnel_error
    assert "Errno 16" not in tunnel_error


def test_unknown_visitor_self_onboarding_and_full_order_loop(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    """New booth visitor replies store name on WhatsApp, gets quotation, and confirms order."""
    from scripts.seed_demo import seed_demo_data

    seed_demo_data(db_session)
    _, owner_token = seed_user(
        db_session,
        fake_auth,
        email="onboard-owner@orderdesk.test",
        role=Role.OWNER,
    )
    headers = {"Authorization": f"Bearer {owner_token}"}
    visitor = "+6287771112223"

    step1 = client.post(
        "/api/v1/dashboard/demo/simulate-message",
        headers=headers,
        json={"sender_number": visitor, "text": "Halo, pesan Beras Premium 5 kg 2 karung"},
    )
    assert step1.status_code == 200
    assert "Nama Toko" in step1.json()["data"]["reply_texts"][0]

    step2 = client.post(
        "/api/v1/dashboard/demo/simulate-message",
        headers=headers,
        json={"sender_number": visitor, "text": "Nama Toko: Toko Booth Uji\nAlamat: Jl. Asia 9"},
    )
    assert step2.status_code == 200
    replies2 = step2.json()["data"]["reply_texts"]
    assert len(replies2) == 1
    assert "Toko Booth Uji" in replies2[0]
    assert "Rp " in replies2[0]
    assert "Balas 'Setuju'" in replies2[0]

    step3 = client.post(
        "/api/v1/dashboard/demo/simulate-message",
        headers=headers,
        json={"sender_number": visitor, "text": "Setuju"},
    )
    assert step3.status_code == 200
    replies3 = step3.json()["data"]["reply_texts"]
    assert len(replies3) == 1
    assert "Nomor Pesanan:" in replies3[0]


def test_random_chat_without_order_intent_gets_no_reply_or_draft(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    """Casual/random messages on a paired number must be silently ignored.

    Regression (16 Dec 2026 live dry-run): a single random word ("Pantek")
    from an unknown number was turned into an order draft and answered with
    an onboarding prompt, because the mock interpreter treats any short
    phrase as a product-like item. Brand-new conversations now only engage
    the order pipeline when the message looks like an order (quantity+unit,
    order verb, stock/price inquiry, or a store-registration pattern).
    """
    from sqlalchemy import func, select

    from modules.orders.infrastructure.models import OrderTaskModel
    from scripts.seed_demo import seed_demo_data

    seed_demo_data(db_session)
    _, owner_token = seed_user(
        db_session,
        fake_auth,
        email="gate-owner@orderdesk.test",
        role=Role.OWNER,
    )
    headers = {"Authorization": f"Bearer {owner_token}"}

    def _order_count() -> int:
        return int(db_session.scalar(select(func.count()).select_from(OrderTaskModel)) or 0)

    tasks_before = _order_count()

    random = client.post(
        "/api/v1/dashboard/demo/simulate-message",
        headers=headers,
        json={"sender_number": "+6287873377571", "text": "Pantek"},
    )
    assert random.status_code == 200, random.text
    assert random.json()["data"]["reply_texts"] == []
    assert random.json()["data"]["order_task_ids"] == []

    casual = client.post(
        "/api/v1/dashboard/demo/simulate-message",
        headers=headers,
        json={"sender_number": "+6287873377572", "text": "Halo, apa kabar? nanti malam jadi kan?"},
    )
    assert casual.status_code == 200, casual.text
    assert casual.json()["data"]["reply_texts"] == []

    assert _order_count() == tasks_before

    # A real order from the same visitor still enters the onboarding flow.
    legit = client.post(
        "/api/v1/dashboard/demo/simulate-message",
        headers=headers,
        json={
            "sender_number": "+6287873377571",
            "text": "Halo, pesan Beras Premium 5 kg 2 karung",
        },
    )
    assert legit.status_code == 200, legit.text
    assert "Nama Toko" in legit.json()["data"]["reply_texts"][0]
    assert _order_count() == tasks_before + 1


def test_conversation_quick_register_reprocesses_order(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    """Operator 1-click quick-register converts unknown visitor thread and issues quotation."""
    from scripts.seed_demo import seed_demo_data

    seed_demo_data(db_session)
    _, owner_token = seed_user(
        db_session,
        fake_auth,
        email="qr-owner@orderdesk.test",
        role=Role.OWNER,
    )
    headers = {"Authorization": f"Bearer {owner_token}"}

    sim = client.post(
        "/api/v1/dashboard/demo/simulate-message",
        headers=headers,
        json={"sender_number": "+6285556667778", "text": "Pesan Minyak Goreng 1 L 2 dus"},
    )
    assert sim.status_code == 200
    conv_id = sim.json()["data"]["conversation_id"]
    assert conv_id is not None

    reg = client.post(
        f"/api/v1/conversations/{conv_id}/quick-register",
        headers=headers,
        json={
            "name": "Warung Demo Cepat",
            "delivery_address": "Jl. Pahlawan 10",
            "reprocess_last_order": True,
        },
    )
    assert reg.status_code == 200
    reg_data = reg.json()["data"]
    assert reg_data["customer_name"] == "Warung Demo Cepat"
    assert reg_data["active_order_task_id"] is not None
    assert any("Rp " in str(m["content"].get("text", "")) for m in reg_data["messages"])
