import json
import logging
import time

from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import SessionLocal
from app.logging_config import setup_logging
from app.provider.simulated import SimulatedProvider
from app.queueing import get_queue
from app.services.lifecycle import start_mandate

logger = logging.getLogger(__name__)


def handle_message(db: Session, body: str, provider: SimulatedProvider) -> None:
    """Process one queue message. Raising an exception leaves the message for retry/DLQ."""
    data = json.loads(body)
    if data.get("type") != "application.accepted":
        logger.warning("ignoring unknown event type %s", data.get("type"))
        return
    application = start_mandate(db, data["application_id"])
    if application is not None:
        provider.schedule_callback(application.id)


def run() -> None:
    setup_logging()
    settings = get_settings()
    queue = get_queue()
    provider = SimulatedProvider(settings)
    logger.info("mandate worker started")
    while True:
        messages = queue.receive(max_messages=10, wait_seconds=10)
        if not messages:
            time.sleep(0.5)
        for message in messages:
            try:
                with SessionLocal() as db:
                    handle_message(db, message.body, provider)
                queue.delete(message.receipt)  # delete only after success
            except Exception:
                # Not deleted: it becomes visible again after the visibility timeout and, after
                # maxReceiveCount attempts, SQS moves it to the dead-letter queue.
                logger.exception(
                    "message %s failed (receive_count=%s)", message.message_id, message.receive_count
                )


if __name__ == "__main__":
    run()
