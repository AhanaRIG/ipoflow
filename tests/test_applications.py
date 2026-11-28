from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select

from app.db import SessionLocal
from app.models import OutboxEvent
from tests.helpers import ADMIN, apply, audit_statuses, login_headers, make_ipo


def outbox_count() -> int:
    with SessionLocal() as db:
        return db.scalar(select(func.count()).select_from(OutboxEvent))


def test_submit_creates_accepted_application_with_outbox_and_audit(client):
    ipo = make_ipo(client)
    headers = login_headers(client)

    response = apply(client, headers, ipo["id"], lots=2, bid_price=100)

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "ACCEPTED"
    assert body["amount"] == 2 * 10 * 100  # lots * lot_size * price
    assert outbox_count() == 1
    assert audit_statuses(body["id"]) == ["RECEIVED", "VALIDATING", "ACCEPTED"]


def test_same_key_same_payload_returns_original_without_duplicates(client):
    ipo = make_ipo(client)
    headers = login_headers(client)

    first = apply(client, headers, ipo["id"], key="key-1")
    second = apply(client, headers, ipo["id"], key="key-1")

    assert first.status_code == 201
    assert second.status_code == 200
    assert second.json()["id"] == first.json()["id"]
    assert outbox_count() == 1


def test_same_key_different_payload_is_a_conflict(client):
    ipo = make_ipo(client)
    headers = login_headers(client)

    apply(client, headers, ipo["id"], key="key-1", lots=1)
    response = apply(client, headers, ipo["id"], key="key-1", lots=2)

    assert response.status_code == 409


def test_idempotency_key_is_required(client):
    ipo = make_ipo(client)
    headers = login_headers(client)
    response = client.post(
        "/applications",
        json={"ipo_id": ipo["id"], "lots": 1, "bid_price": 100, "upi_id": "a@okbank"},
        headers=headers,
    )
    assert response.status_code == 400


def test_second_application_for_same_ipo_is_rejected(client):
    ipo = make_ipo(client)
    headers = login_headers(client)

    apply(client, headers, ipo["id"], key="key-1")
    second = apply(client, headers, ipo["id"], key="key-2")

    assert second.status_code == 201
    assert second.json()["status"] == "REJECTED"
    assert "already exists" in second.json()["reject_reason"]
    assert outbox_count() == 1  # no event for the rejected one


def test_bid_outside_price_band_is_rejected(client):
    ipo = make_ipo(client)
    headers = login_headers(client)
    response = apply(client, headers, ipo["id"], bid_price=500)
    assert response.json()["status"] == "REJECTED"


def test_too_many_lots_is_rejected(client):
    ipo = make_ipo(client, max_lots=2)
    headers = login_headers(client)
    response = apply(client, headers, ipo["id"], lots=3)
    assert response.json()["status"] == "REJECTED"


def test_closed_window_is_rejected(client):
    now = datetime.now(timezone.utc)
    ipo = make_ipo(
        client,
        opens_at=(now - timedelta(days=3)).isoformat(),
        closes_at=(now - timedelta(days=1)).isoformat(),
    )
    headers = login_headers(client)
    response = apply(client, headers, ipo["id"])
    assert response.json()["status"] == "REJECTED"
    assert "not open" in response.json()["reject_reason"]


def test_unknown_ipo_is_404(client):
    headers = login_headers(client)
    assert apply(client, headers, "does-not-exist").status_code == 404


def test_requires_login(client):
    ipo = make_ipo(client)
    response = client.post(
        "/applications",
        json={"ipo_id": ipo["id"], "lots": 1, "bid_price": 100, "upi_id": "a@okbank"},
        headers={"Idempotency-Key": "k"},
    )
    assert response.status_code == 401


def test_cannot_read_someone_elses_application(client):
    ipo = make_ipo(client)
    owner = login_headers(client, email="owner@example.com")
    other = login_headers(client, email="other@example.com")
    application_id = apply(client, owner, ipo["id"]).json()["id"]

    assert client.get(f"/applications/{application_id}", headers=owner).status_code == 200
    assert client.get(f"/applications/{application_id}", headers=other).status_code == 404


def test_admin_can_see_audit_trail(client):
    ipo = make_ipo(client)
    headers = login_headers(client)
    application_id = apply(client, headers, ipo["id"]).json()["id"]
    response = client.get(f"/admin/applications/{application_id}/audit", headers=ADMIN)
    assert [row["to_status"] for row in response.json()] == ["RECEIVED", "VALIDATING", "ACCEPTED"]
