import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from pwdlib import PasswordHash

from app.config.settings import get_settings

_passwords = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return _passwords.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return _passwords.verify(password, password_hash)


def hash_otp(code: str) -> str:
    """HMAC so the database never holds the code the applicant was given."""
    secret = get_settings().jwt_secret.encode()
    return hmac.new(secret, code.encode(), hashlib.sha256).hexdigest()


def otp_matches(code: str, code_hash: str) -> bool:
    return hmac.compare_digest(hash_otp(code), code_hash)


def new_otp_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def create_token(claims: dict[str, Any], *, expires_in: timedelta) -> str:
    settings = get_settings()
    payload = {
        **claims,
        "exp": datetime.now(UTC) + expires_in,
        "iat": datetime.now(UTC),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError as exc:
        raise ValueError("invalid token") from exc
    if not isinstance(payload, dict):
        raise ValueError("invalid token")
    return payload
