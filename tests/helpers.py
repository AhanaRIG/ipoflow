import json
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Application, AuditLog
from app.security import sign_callback

ADMIN = {"X-Admin-Key": "dev-admin-key"}


def make_ipo(client, **overrides) -> dict:
    now = datetime.now(timezone.utc)
    body = {
        "name": "Test Ltd",
        "symbol": f"T{uuid.uuid4().hex[:8]}".upper(),
        "price_min": 90,
        "price_max": 100,
        "lot_size": 10,
        "max_lots": 13,
        "opens_at": (now - timedelta(hours=1)).isoformat(),
        "closes_at": (now + timedelta(days=1)).isoformat(),
    }
    body.update(overrides)
    response = client.post("/admin/ipos", json=body, headers=ADMIN)
    assert response.status_code == 201, response.text
    return response.json()


def login_headers(client, email="investor@example.com", password="Passw0rd!123") -> dict:
    client.post("/auth/register", json={"email": email, "full_name": "Test", "password": password})
    response = client.post("/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def application_body(ipo_id: str, **overrides) -> dict:
    body = {"ipo_id": ipo_id, "lots": 1, "bid_price": 100, "upi_id": "ahana@okbank"}
    body.update(overrides)
    return body


def apply(client, headers, ipo_id, key=None, **overrides):
    return client.post(
        "/applications",
        json=application_body(ipo_id, **overrides),
        headers={**headers, "Idempotency-Key": key or str(uuid.uuid4())},
    )


def post_callback(client, application_id, status="APPROVED", event_id=None, signature=None):
    body = json.dumps(
        {
            "event_id": event_id or str(uuid.uuid4()),
            "application_id": application_id,
            "status": status,
        }
    ).encode()
    return client.post(
        "/provider/callback",
        content=body,
        headers={
            "Content-Type": "application/json",
            "X-Provider-Signature": signature if signature is not None else sign_callback(body),
        },
    )


def get_status(application_id: str) -> str:
    with SessionLocal() as db:
        return db.get(Application, application_id).status


def audit_statuses(application_id: str) -> list[str]:
    with SessionLocal() as db:
        rows = db.scalars(
            select(AuditLog).where(AuditLog.application_id == application_id).order_by(AuditLog.id)
        ).all()
        return [row.to_status for row in rows]
