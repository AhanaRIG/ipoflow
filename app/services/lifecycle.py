import logging
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import IPO, Application, Mandate, OutboxEvent, ProviderCallback, new_id, utcnow
from app.schemas import CallbackIn
from app.state_machine import InvalidTransition, Status, transition

logger = logging.getLogger(__name__)

CALLBACK_TARGETS = {
    "APPROVED": Status.MANDATE_APPROVED,
    "FAILED": Status.MANDATE_FAILED,
    "EXPIRED": Status.MANDATE_EXPIRED,
}


def _locked(db: Session, application_id: str) -> Application | None:
    """Load an application with a row lock (SELECT ... FOR UPDATE on Postgres)."""
    return db.scalar(
        select(Application).where(Application.id == application_id).with_for_update()
    )


def start_mandate(db: Session, application_id: str) -> Application | None:
    """Worker step: ACCEPTED -> MANDATE_PENDING. Safe to call more than once.

    Queues deliver at-least-once, so the same message can arrive twice. The status check
    (under a row lock) plus the unique constraint on mandates.application_id make a second
    delivery a no-op instead of a double mandate.
    """
    application = _locked(db, application_id)
    if application is None:
        logger.warning("mandate requested for unknown application %s", application_id)
        return None
    if application.status != Status.ACCEPTED.value:
        logger.info("skipping %s: already in state %s", application_id, application.status)
        return None

    settings = get_settings()
    provider_ref = f"MND-{new_id()[:12]}"
    db.add(
        Mandate(
            application_id=application.id,
            provider_ref=provider_ref,
            expires_at=utcnow() + timedelta(seconds=settings.mandate_ttl_seconds),
        )
    )
    transition(db, application, Status.MANDATE_PENDING, f"mandate requested ({provider_ref})")
    db.commit()
    return application


def apply_callback(db: Session, payload: CallbackIn, raw: dict) -> str:
    """Handle a provider callback. Returns "applied", "duplicate" or "ignored".

    - The callback is stored first; the unique provider_event_id rejects repeats.
    - Late or out-of-order callbacks (e.g. APPROVED after the mandate already expired)
      are recorded as "ignored" and acknowledged, so the provider stops retrying.
    """
    record = ProviderCallback(
        provider_event_id=payload.event_id,
        application_id=payload.application_id,
        outcome="received",
        raw=raw,
    )
    db.add(record)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        return "duplicate"

    application = _locked(db, payload.application_id)
    outcome = "ignored"
    if application is not None:
        try:
            transition(
                db,
                application,
                CALLBACK_TARGETS[payload.status],
                f"provider callback {payload.event_id}",
            )
            outcome = "applied"
        except InvalidTransition as exc:
            logger.warning("ignored callback %s: %s", payload.event_id, exc)
    record.outcome = outcome
    db.commit()
    return outcome


def reconcile(db: Session, now: datetime | None = None) -> dict:
    """Find and repair inconsistent state.

    1. Mandates stuck in MANDATE_PENDING longer than the TTL -> MANDATE_EXPIRED
       (callback lost, provider down, or worker crashed after the commit).
    2. Report outbox events that were never published (publisher down / queue unavailable).
    """
    settings = get_settings()
    now = now or utcnow()
    cutoff = now - timedelta(seconds=settings.mandate_ttl_seconds)

    stale = db.scalars(
        select(Application)
        .where(
            Application.status == Status.MANDATE_PENDING.value,
            Application.updated_at < cutoff,
        )
        .with_for_update()
    ).all()
    for application in stale:
        transition(db, application, Status.MANDATE_EXPIRED, "reconciliation: mandate timed out")
    unpublished = db.scalar(
        select(func.count()).select_from(OutboxEvent).where(OutboxEvent.published_at.is_(None))
    )
    db.commit()
    return {"expired_mandates": len(stale), "unpublished_outbox_events": unpublished}


def close_ipo(db: Session, ipo_id: str) -> dict | None:
    """Close an IPO window. Idempotent: calling it twice is harmless.

    Resolved applications (approved / failed / expired) move to CLOSED. Applications whose
    mandate is still pending stay as they are until a callback or reconciliation resolves
    them; run close again afterwards to sweep them up.
    """
    ipo = db.scalar(select(IPO).where(IPO.id == ipo_id).with_for_update())
    if ipo is None:
        return None
    ipo.is_closed = True
    resolved = db.scalars(
        select(Application)
        .where(
            Application.ipo_id == ipo_id,
            Application.status.in_(
                [
                    Status.MANDATE_APPROVED.value,
                    Status.MANDATE_FAILED.value,
                    Status.MANDATE_EXPIRED.value,
                ]
            ),
        )
        .with_for_update()
    ).all()
    for application in resolved:
        transition(db, application, Status.CLOSED, "IPO window closed")
    still_pending = db.scalar(
        select(func.count())
        .select_from(Application)
        .where(
            Application.ipo_id == ipo_id,
            Application.status.in_([Status.ACCEPTED.value, Status.MANDATE_PENDING.value]),
        )
    )
    db.commit()
    return {"closed_applications": len(resolved), "still_pending": still_pending}
