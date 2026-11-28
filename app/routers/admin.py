from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import require_admin
from app.models import IPO, Application, AuditLog, OutboxEvent
from app.schemas import ApplicationOut, AuditOut, IPOIn, IPOOut
from app.services.lifecycle import close_ipo, reconcile

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.post("/ipos", response_model=IPOOut, status_code=201)
def create_ipo(payload: IPOIn, db: Session = Depends(get_db)):
    ipo = IPO(**payload.model_dump())
    db.add(ipo)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Symbol already exists") from None
    return ipo


@router.post("/ipos/{ipo_id}/close")
def close(ipo_id: str, db: Session = Depends(get_db)):
    result = close_ipo(db, ipo_id)
    if result is None:
        raise HTTPException(status_code=404, detail="IPO not found")
    return result


@router.get("/applications", response_model=list[ApplicationOut])
def list_applications(
    status: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    query = select(Application).order_by(Application.created_at.desc()).limit(limit)
    if status:
        query = query.where(Application.status == status)
    return db.scalars(query).all()


@router.get("/applications/{application_id}/audit", response_model=list[AuditOut])
def audit_trail(application_id: str, db: Session = Depends(get_db)):
    return db.scalars(
        select(AuditLog).where(AuditLog.application_id == application_id).order_by(AuditLog.id)
    ).all()


@router.get("/stats")
def stats(db: Session = Depends(get_db)):
    """Handy during load tests: where are applications, and is the outbox backing up?"""
    rows = db.execute(select(Application.status, func.count()).group_by(Application.status)).all()
    backlog = db.scalar(
        select(func.count()).select_from(OutboxEvent).where(OutboxEvent.published_at.is_(None))
    )
    return {
        "applications_by_status": {status: count for status, count in rows},
        "outbox_unpublished": backlog,
    }


@router.post("/reconcile")
def run_reconciliation(db: Session = Depends(get_db)):
    return reconcile(db)
