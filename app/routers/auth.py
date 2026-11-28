from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Investor
from app.schemas import InvestorOut, LoginIn, RegisterIn, TokenOut
from app.security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=InvestorOut, status_code=201)
def register(payload: RegisterIn, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if db.scalar(select(Investor).where(Investor.email == email)):
        raise HTTPException(status_code=409, detail="Email already registered")
    investor = Investor(
        email=email, full_name=payload.full_name, password_hash=hash_password(payload.password)
    )
    db.add(investor)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email already registered") from None
    return investor


@router.post("/login", response_model=TokenOut)
def login(payload: LoginIn, db: Session = Depends(get_db)):
    investor = db.scalar(select(Investor).where(Investor.email == payload.email.strip().lower()))
    if investor is None or not verify_password(payload.password, investor.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return TokenOut(access_token=create_access_token(investor.id))
