from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_investor
from app.models import Application, Investor
from app.schemas import ApplicationIn, ApplicationOut
from app.services.applications import DuplicateApplication, IdempotencyConflict, submit_application

router = APIRouter(prefix="/applications", tags=["applications"])


@router.post("", response_model=ApplicationOut, status_code=201)
def create_application(
    payload: ApplicationIn,
    response: Response,
    idempotency_key: Annotated[str | None, Header()] = None,
    investor: Investor = Depends(get_current_investor),
    db: Session = Depends(get_db),
):
    """201 = created now. 200 = replay of an identical earlier request (same Idempotency-Key)."""
    if not idempotency_key or len(idempotency_key) > 128:
        raise HTTPException(
            status_code=400, detail="Idempotency-Key header is required (max 128 characters)"
        )
    try:
        application, created = submit_application(db, investor, payload, idempotency_key)
    except LookupError:
        raise HTTPException(status_code=404, detail="IPO not found") from None
    except IdempotencyConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    except DuplicateApplication as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    if not created:
        response.status_code = 200
    return application


@router.get("", response_model=list[ApplicationOut])
def list_my_applications(
    investor: Investor = Depends(get_current_investor), db: Session = Depends(get_db)
):
    return db.scalars(
        select(Application)
        .where(Application.investor_id == investor.id)
        .order_by(Application.created_at.desc())
        .limit(50)
    ).all()


@router.get("/{application_id}", response_model=ApplicationOut)
def get_application(
    application_id: str,
    investor: Investor = Depends(get_current_investor),
    db: Session = Depends(get_db),
):
    application = db.get(Application, application_id)
    # 404 (not 403) for other people's applications: do not reveal that the id exists.
    if application is None or application.investor_id != investor.id:
        raise HTTPException(status_code=404, detail="Application not found")
    return application
