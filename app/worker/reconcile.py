import logging

from app.db import SessionLocal
from app.logging_config import setup_logging
from app.services.lifecycle import reconcile

logger = logging.getLogger(__name__)

if __name__ == "__main__":
    # Run on a schedule (cron locally; EventBridge Scheduler + ECS task on AWS).
    setup_logging()
    with SessionLocal() as db:
        logger.info("reconciliation result: %s", reconcile(db))
