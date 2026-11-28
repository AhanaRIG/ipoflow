import json
import logging
import time

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.logging_config import setup_logging
from app.models import OutboxEvent, utcnow
from app.queueing import MessageQueue, get_queue

logger = logging.getLogger(__name__)


def publish_pending(db: Session, queue: MessageQueue, batch_size: int = 50) -> int:
    """Send unpublished outbox rows to the queue. Returns how many were published.

    FOR UPDATE SKIP LOCKED lets several publisher processes run without sending the same row.
    If the process dies after queue.send() but before commit(), the event is sent again later:
    delivery is at-least-once, which is why the consumer is idempotent.
    """
    events = db.scalars(
        select(OutboxEvent)
        .where(OutboxEvent.published_at.is_(None))
        .order_by(OutboxEvent.id)
        .limit(batch_size)
        .with_for_update(skip_locked=True)
    ).all()
    published = 0
    for event in events:
        try:
            queue.send(
                json.dumps(
                    {
                        "event_id": event.event_id,
                        "type": event.event_type,
                        "application_id": event.aggregate_id,
                    }
                )
            )
            event.published_at = utcnow()
            published += 1
        except Exception:
            event.attempts += 1
            logger.exception("failed to publish outbox event %s", event.event_id)
    db.commit()
    return published


def run(poll_seconds: float = 1.0) -> None:
    setup_logging()
    queue = get_queue()
    logger.info("outbox publisher started")
    while True:
        try:
            with SessionLocal() as db:
                count = publish_pending(db, queue)
        except Exception:
            logger.exception("publisher loop error")
            count = 0
        if count == 0:
            time.sleep(poll_seconds)


if __name__ == "__main__":
    run()
