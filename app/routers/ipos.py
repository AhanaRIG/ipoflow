from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import IPO
from app.schemas import IPOOut

router = APIRouter(prefix="/ipos", tags=["ipos"])


@router.get("", response_model=list[IPOOut])
def list_ipos(db: Session = Depends(get_db)):
    return db.scalars(select(IPO).order_by(IPO.opens_at.desc()).limit(100)).all()


@router.get("/{ipo_id}", response_model=IPOOut)
def get_ipo(ipo_id: str, db: Session = Depends(get_db)):
    ipo = db.get(IPO, ipo_id)
    if ipo is None:
        raise HTTPException(status_code=404, detail="IPO not found")
    return ipo
