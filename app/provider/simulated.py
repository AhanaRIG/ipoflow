import json
import logging
import random
import threading
import uuid

import httpx

from app.config import Settings
from app.security import sign_callback

logger = logging.getLogger(__name__)


class SimulatedProvider:
    """Pretends to be a UPI/payment provider. It never moves money.

    After a mandate is created it calls back (signed, like a real webhook) some seconds later.
    It can also fail, expire, or send the same callback twice, so you can watch the system cope.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def decide_outcome(self) -> str:
        roll = random.random()
        if roll < self.settings.provider_failure_rate:
            return "FAILED"
        if roll < self.settings.provider_failure_rate + self.settings.provider_expire_rate:
            return "EXPIRED"
        return "APPROVED"

    def schedule_callback(self, application_id: str) -> None:
        if not self.settings.provider_auto_callback:
            return
        timer = threading.Timer(
            self.settings.provider_callback_delay_seconds,
            self._deliver,
            args=(application_id, self.decide_outcome()),
        )
        timer.daemon = True
        timer.start()

    def _deliver(self, application_id: str, status: str) -> None:
        payload = {"event_id": str(uuid.uuid4()), "application_id": application_id, "status": status}
        body = json.dumps(payload).encode()
        headers = {"Content-Type": "application/json", "X-Provider-Signature": sign_callback(body)}
        attempts = 2 if random.random() < self.settings.provider_duplicate_callback_rate else 1
        for _ in range(attempts):
            try:
                httpx.post(
                    self.settings.provider_callback_url, content=body, headers=headers, timeout=5
                )
            except httpx.HTTPError:
                # Real providers retry; here the reconciliation job expires the mandate instead.
                logger.warning("callback delivery failed for %s", application_id)
