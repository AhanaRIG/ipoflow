import json
import logging
import uuid
from dataclasses import dataclass
from functools import lru_cache
from typing import Protocol

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)


@dataclass
class QueueMessage:
    message_id: str
    body: str
    receipt: str
    receive_count: int = 1


class MessageQueue(Protocol):
    def send(self, body: str) -> None: ...

    def receive(self, max_messages: int = 10, wait_seconds: int = 0) -> list[QueueMessage]: ...

    def delete(self, receipt: str) -> None: ...


class MemoryQueue:
    """In-process queue for tests. Messages stay until deleted, like an un-acked SQS message."""

    def __init__(self) -> None:
        self._messages: dict[str, QueueMessage] = {}

    def send(self, body: str) -> None:
        message_id = str(uuid.uuid4())
        self._messages[message_id] = QueueMessage(message_id, body, receipt=message_id)

    def receive(self, max_messages: int = 10, wait_seconds: int = 0) -> list[QueueMessage]:
        batch = list(self._messages.values())[:max_messages]
        for message in batch:
            message.receive_count += 1
        return batch

    def delete(self, receipt: str) -> None:
        self._messages.pop(receipt, None)

    def clear(self) -> None:
        self._messages.clear()

    def __len__(self) -> int:
        return len(self._messages)


class SqsQueue:
    """SQS client. Talks to ElasticMQ locally (SQS_ENDPOINT_URL) or to real SQS on AWS."""

    def __init__(self, settings: Settings) -> None:
        import boto3  # imported lazily so tests do not need AWS config

        self._sqs = boto3.client(
            "sqs", region_name=settings.aws_region, endpoint_url=settings.sqs_endpoint_url
        )
        if settings.sqs_queue_url:
            # AWS: the queue and its DLQ were created by Terraform.
            self._url = settings.sqs_queue_url
            return

        # Local development: create the queue + DLQ if they do not exist yet.
        dlq_url = self._create(settings.sqs_dlq_name, settings)
        dlq_arn = self._sqs.get_queue_attributes(QueueUrl=dlq_url, AttributeNames=["QueueArn"])[
            "Attributes"
        ]["QueueArn"]
        self._url = self._create(
            settings.sqs_queue_name,
            settings,
            {
                "VisibilityTimeout": "30",
                "RedrivePolicy": json.dumps(
                    {
                        "deadLetterTargetArn": dlq_arn,
                        "maxReceiveCount": str(settings.sqs_max_receives),
                    }
                ),
            },
        )

    def _create(self, name: str, settings: Settings, attributes: dict | None = None) -> str:
        response = self._sqs.create_queue(QueueName=name, Attributes=attributes or {})
        if settings.sqs_endpoint_url:
            # Local emulators can return a URL with an unreachable hostname; build it ourselves.
            return f"{settings.sqs_endpoint_url.rstrip('/')}/000000000000/{name}"
        return response["QueueUrl"]

    def send(self, body: str) -> None:
        self._sqs.send_message(QueueUrl=self._url, MessageBody=body)

    def receive(self, max_messages: int = 10, wait_seconds: int = 10) -> list[QueueMessage]:
        response = self._sqs.receive_message(
            QueueUrl=self._url,
            MaxNumberOfMessages=max_messages,
            WaitTimeSeconds=wait_seconds,
            AttributeNames=["ApproximateReceiveCount"],
        )
        return [
            QueueMessage(
                message_id=m["MessageId"],
                body=m["Body"],
                receipt=m["ReceiptHandle"],
                receive_count=int(m.get("Attributes", {}).get("ApproximateReceiveCount", 1)),
            )
            for m in response.get("Messages", [])
        ]

    def delete(self, receipt: str) -> None:
        self._sqs.delete_message(QueueUrl=self._url, ReceiptHandle=receipt)


@lru_cache
def get_queue() -> MessageQueue:
    settings = get_settings()
    if settings.queue_backend == "sqs":
        return SqsQueue(settings)
    return MemoryQueue()
