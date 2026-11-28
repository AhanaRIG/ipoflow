from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db import get_db
from app.logging_config import setup_logging
from app.routers import admin, applications, auth, ipos, provider

setup_logging()

app = FastAPI(
    title="IPOFlow",
    version="0.1.0",
    description="Educational simulation of IPO application and payment-mandate processing. "
    "No real money, exchange, broker or bank is involved.",
)

app.include_router(auth.router)
app.include_router(ipos.router)
app.include_router(applications.router)
app.include_router(provider.router)
app.include_router(admin.router)


@app.get("/health", tags=["ops"])
def health():
    """Liveness: the process is up. Use this for the ALB / ECS container health check."""
    return {"status": "ok"}


@app.get("/ready", tags=["ops"])
def ready(db: Session = Depends(get_db)):
    """Readiness: the database answers."""
    db.execute(text("SELECT 1"))
    return {"status": "ready"}
