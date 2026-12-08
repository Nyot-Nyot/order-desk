"""Integration tests for Phase 4 Durable Workflow, resumption, idempotency, and timeouts."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from modules.agent.infrastructure.mock_provider import DeterministicMockAIProvider
from modules.customers.infrastructure.models import CustomerModel
from modules.integrations.whatsapp.adapter import MockWhatsAppGateway
from modules.integrations.whatsapp.contracts import OutboundSendResult
from modules.inventory.application.services import InventoryService
from modules.orders.domain.rules import WorkflowState
from modules.pricing.application.services import PricingService
from modules.products.application.services import ProductService
from modules.products.infrastructure.models import ProductAliasModel, ProductModel
from modules.workflows.application.services import WorkflowService
from modules.workflows.infrastructure.models import OutboxEventModel
from shared.exceptions.errors import ExternalServiceError, ValidationAppError
from shared.security.rbac import Role
from tests.conftest import FakeAuthGateway, seed_user


def _seed_workflow_fixtures(db_session: Session) -> None:
    customer = CustomerModel(
        customer_code="CUS001",
        name="Toko Makmur",
        whatsapp_number="+6281234567890",
        status="active",
        default_delivery_address="Jl. Merdeka No. 1",
    )
    rice = ProductModel(
        sku="BR001",
        name="Beras Premium 5 kg",
        base_unit="kg",
        selling_unit="karung",
        status="active",
    )
    oil_1l = ProductModel(
        sku="MY001",
        name="Minyak Goreng 1 L",
        base_unit="botol",
        selling_unit="dus",
        status="active",
    )
    oil_2l = ProductModel(
        sku="MY002",
        name="Minyak Goreng 2 L",
        base_unit="botol",
        selling_unit="dus",
        status="active",
    )
    db_session.add_all([customer, rice, oil_1l, oil_2l])
    db_session.flush()

    db_session.add_all(
        [
            ProductAliasModel(
                product_id=rice.id,
                alias="beras premium",
                normalized_alias="beras premium",
            ),
            ProductAliasModel(
                product_id=oil_1l.id,
                alias="minyak kuning",
                normalized_alias="minyak kuning",
            ),
            ProductAliasModel(
                product_id=oil_2l.id,
                alias="minyak kuning",
                normalized_alias="minyak kuning",
            ),
        ]
    )
    db_session.commit()

    products = ProductService(db_session)
    pricing = PricingService(db_session)
    pl = pricing.create_price_list(code="GEN", name="General")
    now = datetime.now(UTC)
    for prod, unit, price in [
        (rice, "karung", Decimal("100000.00")),
        (oil_1l, "dus", Decimal("180000.00")),
        (oil_2l, "dus", Decimal("340000.00")),
    ]:
        pricing.set_product_price(
            price_list_id=pl.id,
            product_id=prod.id,
            selling_unit=unit,
            unit_price=price,
            effective_from=now - timedelta(days=1),
        )

    inv = InventoryService(db_session, product_service=products)
    for prod, unit in [(rice, "karung"), (oil_1l, "dus"), (oil_2l, "dus")]:
        inv.upsert_stock(
            product_id=prod.id,
            available_quantity=Decimal("20"),
            unit=unit,
            recorded_at=now,
        )


def test_durable_resumption_idempotency_timeline_and_audit(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    _, staff_token = seed_user(
        db_session,
        fake_auth,
        email="staff@orderdesk.test",
        role=Role.STAFF,
    )
    _seed_workflow_fixtures(db_session)

    # 1. Customer sends message with 1 clear item and 1 ambiguous item -> waiting_for_customer
    interp = client.post(
        "/api/v1/orders/interpret",
        headers={"Authorization": f"Bearer {staff_token}"},
        json={
            "whatsapp_number": "081234567890",
            "message": "Pesan beras premium 2 karung sama minyak kuning 1 dus",
        },
    )
    assert interp.status_code == 200
    task = interp.json()["data"]["order_task"]
    assert task["workflow_state"] == "waiting_for_customer"
    order_id = task["id"]

    # 2. Simulate customer replying hours later -> resumes workflow from DB, preserves BR001
    reply_resp = client.post(
        f"/api/v1/orders/{order_id}/reply",
        headers={"Authorization": f"Bearer {staff_token}"},
        json={
            "message": "Minyak Goreng 1 L 1 dus",
            "idempotency_key": "reply-evt-001",
        },
    )
    assert reply_resp.status_code == 200
    resumed = reply_resp.json()["data"]
    assert resumed["deduplicated"] is False
    assert resumed["order_task"]["workflow_state"] == "quotation_ready"
    assert resumed["order_task"]["validation_status"] == "valid"
    # 2 * 100k + 1 * 180k = 380k
    assert Decimal(resumed["order_task"]["draft"]["total_amount"]) == Decimal("380000.00")

    # 3. Duplicate reply event with same idempotency key is safely deduplicated
    dup_resp = client.post(
        f"/api/v1/orders/{order_id}/reply",
        headers={"Authorization": f"Bearer {staff_token}"},
        json={
            "message": "Minyak Goreng 1 L 1 dus",
            "idempotency_key": "reply-evt-001",
        },
    )
    assert dup_resp.status_code == 200
    assert dup_resp.json()["data"]["deduplicated"] is True

    # 4. Timeline and audit logs contain recorded events
    timeline_resp = client.get(
        f"/api/v1/orders/{order_id}/timeline",
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert timeline_resp.status_code == 200
    timeline = timeline_resp.json()["data"]
    assert any(item["title"] == "customer.replied" for item in timeline)

    audit_resp = client.get(
        "/api/v1/audit-logs",
        params={"order_task_id": order_id},
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert audit_resp.status_code == 200
    assert audit_resp.json()["data"]["meta"]["total"] >= 1


def test_workflow_timeout_retry_and_outbox_publishing(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    _, staff_token = seed_user(
        db_session,
        fake_auth,
        email="staff@orderdesk.test",
        role=Role.STAFF,
    )
    _seed_workflow_fixtures(db_session)

    interp = client.post(
        "/api/v1/orders/interpret",
        headers={"Authorization": f"Bearer {staff_token}"},
        json={
            "whatsapp_number": "081234567890",
            "message": "Pesan minyak kuning 1 dus",
        },
    )
    order_id = interp.json()["data"]["order_task"]["id"]

    now = datetime.now(UTC)
    wf = WorkflowService(db_session, ai_provider=DeterministicMockAIProvider())
    wf.set_clarification_deadline(order_id, hours=2, as_of=now)

    # Not expired before deadline
    assert wf.expire_timed_out_workflows(as_of=now + timedelta(hours=1)) == []

    # Expired after deadline, draft preserved, cannot reply afterwards
    expired = wf.expire_timed_out_workflows(as_of=now + timedelta(hours=3))
    assert len(expired) == 1
    assert expired[0].workflow_state == WorkflowState.EXPIRED.value
    assert expired[0].draft is not None

    late_reply = client.post(
        f"/api/v1/orders/{order_id}/reply",
        headers={"Authorization": f"Bearer {staff_token}"},
        json={"message": "Minyak Goreng 1 L 1 dus", "idempotency_key": "late-001"},
    )
    assert late_reply.status_code == 409
    assert late_reply.json()["error"]["code"] == "WORKFLOW_NOT_RESUMABLE"

    # Retry policy: transient error schedules retry; permanent escalates to human_required
    interp2 = client.post(
        "/api/v1/orders/interpret",
        headers={"Authorization": f"Bearer {staff_token}"},
        json={
            "whatsapp_number": "081234567890",
            "message": "Pesan minyak kuning 1 dus",
        },
    )
    order_id_2 = interp2.json()["data"]["order_task"]["id"]

    retried = wf.handle_step_failure(
        order_id_2,
        step="ai_call",
        exc=ExternalServiceError(message="NIM timeout"),
        max_attempts=2,
        as_of=now,
    )
    assert retried.retry_count == 1
    assert retried.workflow_state == WorkflowState.WAITING_FOR_CUSTOMER.value

    escalated = wf.handle_step_failure(
        order_id_2,
        step="validation",
        exc=ValidationAppError(message="Invalid SKU"),
        max_attempts=2,
        as_of=now,
    )
    assert escalated.workflow_state == WorkflowState.HUMAN_REQUIRED.value

    # Outbox publishes due events reliably
    published_ids: list[str] = []

    def _publish(ev: OutboxEventModel) -> None:
        published_ids.append(str(ev.id))

    pub_count, fail_count = wf.publish_pending_outbox(_publish, as_of=now + timedelta(minutes=5))
    assert pub_count >= 1
    assert fail_count == 0


def test_outbox_publishes_via_whatsapp_gateway(
    client: TestClient,
    db_session: Session,
    fake_auth: FakeAuthGateway,
) -> None:
    """Outbox clarification/quotation events are dispatched through WhatsAppGateway."""
    _, staff_token = seed_user(
        db_session,
        fake_auth,
        email="staff-outbox@orderdesk.test",
        role=Role.STAFF,
    )

    customer = CustomerModel(
        customer_code="CUS-OUTBOX",
        name="Outbox Customer",
        whatsapp_number="+6281234567890",
        status="active",
    )
    db_session.add(customer)
    db_session.flush()

    from modules.orders.infrastructure.models import OrderTaskModel
    from modules.workflows.infrastructure.models import OutboxEventModel

    task = OrderTaskModel(
        task_number="ORD-OUTBOX-001",
        customer_id=customer.id,
        workflow_state="waiting_for_customer",
    )
    db_session.add(task)
    db_session.flush()

    clarification_event = OutboxEventModel(
        order_task_id=task.id,
        event_type="clarification.requested",
        payload={"message": "Mohon konfirmasi jumlah minyak goreng"},
        status="pending",
    )
    quotation_event = OutboxEventModel(
        order_task_id=task.id,
        event_type="quotation.ready",
        payload={"order_task_id": str(task.id)},
        status="pending",
    )
    db_session.add_all([clarification_event, quotation_event])
    db_session.commit()

    whatsapp = MockWhatsAppGateway(app_secret="test-secret")
    wf = WorkflowService(db_session)

    published, failed = wf.publish_pending_outbox(
        lambda ev: _publish_via_whatsapp(db_session, whatsapp, ev),
        as_of=datetime.now(UTC),
    )
    assert published == 2, f"expected 2 published, got {published}, failed={failed}"
    assert failed == 0

    sent_texts = [m["text"] for m in whatsapp.store.sent_messages]
    assert any("Mohon konfirmasi jumlah minyak goreng" in t for t in sent_texts)
    assert any("siap untuk dikonfirmasi" in t for t in sent_texts)

    # Published events are no longer pending
    pending = wf._repo.list_pending_outbox(as_of=datetime.now(UTC))
    assert len(pending) == 0


def _publish_via_whatsapp(
    db: Session, whatsapp: MockWhatsAppGateway, event: OutboxEventModel
) -> None:
    """Publish a single outbox event via WhatsApp, mirroring the Celery dispatcher."""
    from modules.customers.infrastructure.models import CustomerModel
    from modules.orders.infrastructure.models import OrderTaskModel

    task: OrderTaskModel | None = None
    if event.order_task_id is not None:
        task = db.get(OrderTaskModel, event.order_task_id)

    recipient: str | None = None
    if task is not None and task.customer_id is not None:
        customer = db.get(CustomerModel, task.customer_id)
        if customer is not None:
            recipient = customer.whatsapp_number

    text: str | None = None
    if event.event_type == "clarification.requested":
        text = str(event.payload.get("message") or "")
    elif event.event_type == "quotation.ready":
        order_task_id = event.payload.get("order_task_id") or str(
            event.order_task_id or ""
        )
        text = f"Pesanan {order_task_id} telah tervalidasi dan siap untuk dikonfirmasi."

    if not recipient or not text:
        return

    result: OutboundSendResult = whatsapp.send_text(recipient, text)
    if result.status != "sent" and result.error_message:
        raise RuntimeError(result.error_message or "WhatsApp send failed")
