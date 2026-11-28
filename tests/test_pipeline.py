from datetime import timedelta

from sqlalchemy import func, select

from app.config import get_settings
from app.db import SessionLocal
from app.models import Mandate, OutboxEvent, utcnow
from app.provider.simulated import SimulatedProvider
from app.queueing import get_queue
from app.services.lifecycle import reconcile
from app.worker.mandate_worker import handle_message
from app.worker.outbox_publisher import publish_pending
from tests.helpers import (
    ADMIN,
    apply,
    audit_statuses,
    get_status,
    login_headers,
    make_ipo,
    post_callback,
)


def accepted_application(client) -> str:
    ipo = make_ipo(client)
    headers = login_headers(client)
    return apply(client, headers, ipo["id"]).json()["id"]


def run_publisher_and_worker() -> int:
    """Outbox -> queue -> worker, the way the two background processes do it."""
    queue = get_queue()
    provider = SimulatedProvider(get_settings())
    with SessionLocal() as db:
        published = publish_pending(db, queue)
    for message in queue.receive():
        with SessionLocal() as db:
            handle_message(db, message.body, provider)
        queue.delete(message.receipt)
    return published


def test_outbox_to_mandate_pending(client):
    application_id = accepted_application(client)

    assert run_publisher_and_worker() == 1

    assert get_status(application_id) == "MANDATE_PENDING"
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Mandate)) == 1
        assert db.scalar(
            select(func.count()).select_from(OutboxEvent).where(OutboxEvent.published_at.is_(None))
        ) == 0


def test_duplicate_message_delivery_is_harmless(client):
    application_id = accepted_application(client)
    queue = get_queue()
    provider = SimulatedProvider(get_settings())
    with SessionLocal() as db:
        publish_pending(db, queue)
    message = queue.receive()[0]

    for _ in range(3):  # the same message delivered three times
        with SessionLocal() as db:
            handle_message(db, message.body, provider)

    assert get_status(application_id) == "MANDATE_PENDING"
    assert audit_statuses(application_id).count("MANDATE_PENDING") == 1
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Mandate)) == 1


def test_callback_approves_and_duplicates_are_ignored(client):
    application_id = accepted_application(client)
    run_publisher_and_worker()

    first = post_callback(client, application_id, "APPROVED", event_id="evt-1")
    again = post_callback(client, application_id, "APPROVED", event_id="evt-1")

    assert first.json() == {"result": "applied"}
    assert again.json() == {"result": "duplicate"}
    assert get_status(application_id) == "MANDATE_APPROVED"


def test_callback_with_bad_signature_is_rejected(client):
    application_id = accepted_application(client)
    response = post_callback(client, application_id, signature="deadbeef")
    assert response.status_code == 401


def test_callback_before_mandate_exists_is_ignored(client):
    application_id = accepted_application(client)  # still ACCEPTED, no mandate yet
    response = post_callback(client, application_id, "APPROVED")
    assert response.json() == {"result": "ignored"}
    assert get_status(application_id) == "ACCEPTED"


def test_reconciliation_expires_stale_mandates(client):
    application_id = accepted_application(client)
    run_publisher_and_worker()

    with SessionLocal() as db:
        result = reconcile(db, now=utcnow() + timedelta(hours=1))

    assert result["expired_mandates"] == 1
    assert get_status(application_id) == "MANDATE_EXPIRED"


def test_late_callback_after_expiry_cannot_flip_state(client):
    application_id = accepted_application(client)
    run_publisher_and_worker()
    with SessionLocal() as db:
        reconcile(db, now=utcnow() + timedelta(hours=1))

    late = post_callback(client, application_id, "APPROVED")

    assert late.json() == {"result": "ignored"}
    assert get_status(application_id) == "MANDATE_EXPIRED"


def test_closing_an_ipo_is_idempotent(client):
    ipo = make_ipo(client)
    headers = login_headers(client)
    application_id = apply(client, headers, ipo["id"]).json()["id"]
    run_publisher_and_worker()
    post_callback(client, application_id, "APPROVED")

    first = client.post(f"/admin/ipos/{ipo['id']}/close", headers=ADMIN)
    second = client.post(f"/admin/ipos/{ipo['id']}/close", headers=ADMIN)

    assert first.json()["closed_applications"] == 1
    assert second.json()["closed_applications"] == 0
    assert get_status(application_id) == "CLOSED"


def test_health_and_ready(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/ready").json() == {"status": "ready"}
