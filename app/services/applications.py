import hashlib
import json
import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import IPO, Application, AuditLog, Investor, OutboxEvent, new_id, utcnow
from app.schemas import ApplicationIn
from app.state_machine import Status, transition

logger = logging.getLogger(__name__)


class IdempotencyConflict(Exception):
    """Same Idempotency-Key reused with a different request body."""


class DuplicateApplication(Exception):
    """Lost a race: another request created the active application for this IPO first."""


def _as_utc(value: datetime) -> datetime:
    # SQLite returns naive datetimes; Postgres returns aware ones. Normalise to aware UTC.
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def request_hash(payload: ApplicationIn) -> str:
    canonical = json.dumps(payload.model_dump(), sort_keys=True)
    return hashlib.sha256(canonical.encode()).hexdigest()


def _find_by_key(db: Session, investor_id: str, key: str) -> Application | None:
    return db.scalar(
        select(Application).where(
            Application.investor_id == investor_id, Application.idempotency_key == key
        )
    )


def _replay(existing: Application, payload_hash: str) -> Application:
    if existing.request_hash != payload_hash:
        raise IdempotencyConflict("Idempotency-Key was already used with a different request")
    return existing


def _validate(db: Session, ipo: IPO, investor_id: str, payload: ApplicationIn) -> str | None:
    """Return a rejection reason, or None if the application passes the business rules."""
    now = utcnow()
    if ipo.is_closed or now < _as_utc(ipo.opens_at) or now > _as_utc(ipo.closes_at):
        return "IPO is not open for applications"
    if not ipo.price_min <= payload.bid_price <= ipo.price_max:
        return f"Bid price must be between {ipo.price_min} and {ipo.price_max}"
    if payload.lots > ipo.max_lots:
        return f"At most {ipo.max_lots} lots are allowed"
    already = db.scalar(
        select(Application.id)
        .where(
            Application.investor_id == investor_id,
            Application.ipo_id == ipo.id,
            Application.active_dedupe_key.is_not(None),
        )
        .limit(1)
    )
    if already:
        return "An active application already exists for this IPO"
    return None


def submit_application(
    db: Session, investor: Investor, payload: ApplicationIn, idempotency_key: str
) -> tuple[Application, bool]:
    """Create an application. Returns (application, created).

    created=False means this was a replay of an earlier identical request.
    Business state, audit rows and the outbox event are written in ONE transaction.
    """
    investor_id = investor.id
    payload_hash = request_hash(payload)

    existing = _find_by_key(db, investor_id, idempotency_key)
    if existing:
        return _replay(existing, payload_hash), False

    ipo = db.get(IPO, payload.ipo_id)
    if ipo is None:
        raise LookupError("IPO not found")

    application = Application(
        id=new_id(),
        investor_id=investor_id,
        ipo_id=ipo.id,
        idempotency_key=idempotency_key,
        request_hash=payload_hash,
        lots=payload.lots,
        bid_price=payload.bid_price,
        upi_id=payload.upi_id,
        amount=payload.lots * ipo.lot_size * payload.bid_price,
        status=Status.RECEIVED.value,
    )
    db.add(application)
    try:
        db.flush()  # a concurrent request with the same key fails here (unique constraint)
    except IntegrityError:
        db.rollback()
        existing = _find_by_key(db, investor_id, idempotency_key)
        if existing:
            return _replay(existing, payload_hash), False
        raise

    db.add(
        AuditLog(
            application_id=application.id,
            from_status=None,
            to_status=Status.RECEIVED.value,
            reason="submitted",
        )
    )
    transition(db, application, Status.VALIDATING)

    reason = _validate(db, ipo, investor_id, payload)
    if reason:
        application.reject_reason = reason
        transition(db, application, Status.REJECTED, reason)
    else:
        application.active_dedupe_key = f"{investor_id}:{ipo.id}"
        transition(db, application, Status.ACCEPTED, "validation passed")
        db.add(
            OutboxEvent(
                aggregate_id=application.id,
                event_type="application.accepted",
                payload={"application_id": application.id},
            )
        )

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = _find_by_key(db, investor_id, idempotency_key)
        if existing:
            return _replay(existing, payload_hash), False
        raise DuplicateApplication("An active application already exists for this IPO") from None

    logger.info("application %s -> %s", application.id, application.status)
    return application, True
