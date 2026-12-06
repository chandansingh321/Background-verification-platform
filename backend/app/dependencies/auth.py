from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.exceptions import AppError
from app.services.workflow import require_admin

_bearer = HTTPBearer(auto_error=False)


def bearer_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> str:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppError("Sign in again to continue.", status_code=401, code="unauthorized")
    return credentials.credentials


def current_admin(token: str = Depends(bearer_token)) -> str:
    return require_admin(token)
