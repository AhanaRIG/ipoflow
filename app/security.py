import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone

import jwt

from app.config import get_settings


def hash_password(password: str) -> str:
    iterations = get_settings().password_hash_iterations
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
    return f"pbkdf2_sha256${iterations}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, iterations, salt_hex, digest_hex = stored.split("$")
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(salt_hex), int(iterations)
        )
    except ValueError:
        return False
    return hmac.compare_digest(digest.hex(), digest_hex)


def create_access_token(investor_id: str) -> str:
    settings = get_settings()
    expires = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)
    return jwt.encode({"sub": investor_id, "exp": expires}, settings.jwt_secret, algorithm="HS256")


def decode_access_token(token: str) -> str:
    """Return the investor id, or raise jwt.PyJWTError."""
    payload = jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"])
    return payload["sub"]


def sign_callback(body: bytes) -> str:
    secret = get_settings().provider_webhook_secret.encode()
    return hmac.new(secret, body, hashlib.sha256).hexdigest()


def verify_callback_signature(body: bytes, signature: str) -> bool:
    return hmac.compare_digest(sign_callback(body), signature)
