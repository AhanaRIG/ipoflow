from enum import StrEnum

from sqlalchemy.orm import Session

from app.models import Application, AuditLog


class Status(StrEnum):
    RECEIVED = "RECEIVED"
    VALIDATING = "VALIDATING"
    REJECTED = "REJECTED"
    ACCEPTED = "ACCEPTED"
    MANDATE_PENDING = "MANDATE_PENDING"
    MANDATE_APPROVED = "MANDATE_APPROVED"
    MANDATE_FAILED = "MANDATE_FAILED"
    MANDATE_EXPIRED = "MANDATE_EXPIRED"
    CLOSED = "CLOSED"


ALLOWED: dict[Status, set[Status]] = {
    Status.RECEIVED: {Status.VALIDATING},
    Status.VALIDATING: {Status.ACCEPTED, Status.REJECTED},
    Status.ACCEPTED: {Status.MANDATE_PENDING},
    Status.MANDATE_PENDING: {
        Status.MANDATE_APPROVED,
        Status.MANDATE_FAILED,
        Status.MANDATE_EXPIRED,
    },
    Status.MANDATE_APPROVED: {Status.CLOSED},
    Status.MANDATE_FAILED: {Status.CLOSED},
    Status.MANDATE_EXPIRED: {Status.CLOSED},
    Status.REJECTED: set(),
    Status.CLOSED: set(),
}


class InvalidTransition(Exception):
    pass


def can_transition(current: Status, target: Status) -> bool:
    return target in ALLOWED.get(current, set())


def transition(
    db: Session, application: Application, target: Status, reason: str | None = None
) -> None:
    """Move an application to a new state, or raise InvalidTransition.

    Every successful transition writes an audit row in the same DB transaction.
    The caller is responsible for committing.
    """
    current = Status(application.status)
    if not can_transition(current, target):
        raise InvalidTransition(f"{current.value} -> {target.value} is not allowed")
    db.add(
        AuditLog(
            application_id=application.id,
            from_status=current.value,
            to_status=target.value,
            reason=reason,
        )
    )
    application.status = target.value
