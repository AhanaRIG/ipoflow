import hmac
from typing import Annotated

import jwt
from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models import Investor
from app.security import decode_access_token

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_investor(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Session = Depends(get_db),
) -> Investor:
    if credentials is None:
        raise HTTPException(status_code=401, detail="Missing bearer token")
    try:
        investor_id = decode_access_token(credentials.credentials)
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token") from None
    investor = db.get(Investor, investor_id)
    if investor is None:
        raise HTTPException(status_code=401, detail="Unknown investor")
    return investor


def require_admin(x_admin_key: Annotated[str | None, Header()] = None) -> None:
    expected = get_settings().admin_api_key
    if not x_admin_key or not hmac.compare_digest(x_admin_key, expected):
        raise HTTPException(status_code=401, detail="Invalid admin key")
