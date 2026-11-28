import json
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas import CallbackIn
from app.security import verify_callback_signature
from app.services.lifecycle import apply_callback

router = APIRouter(prefix="/provider", tags=["provider-simulator"])


async def raw_body(request: Request) -> bytes:
    return await request.body()


@router.post("/callback")
def receive_callback(
    body: Annotated[bytes, Depends(raw_body)],
    x_provider_signature: Annotated[str | None, Header()] = None,
    db: Session = Depends(get_db),
):
    """Webhook from the simulated payment provider. The HMAC signature covers the raw body."""
    if not x_provider_signature or not verify_callback_signature(body, x_provider_signature):
        raise HTTPException(status_code=401, detail="Invalid signature")
    try:
        payload = CallbackIn.model_validate_json(body)
    except ValidationError:
        raise HTTPException(status_code=422, detail="Invalid callback payload") from None
    result = apply_callback(db, payload, json.loads(body))
    return {"result": result}
