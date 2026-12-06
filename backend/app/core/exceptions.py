from collections.abc import Sequence

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.core.logging import get_logger
from app.schemas.errors import ErrorBody, ErrorResponse

logger = get_logger(__name__)


class AppError(Exception):
    """A failure we expect and can explain to the client without internals."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = 400,
        code: str = "request_error",
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


def sanitize_validation_errors(errors: Sequence[object]) -> list[dict[str, object]]:
    """Keep field and message only.

    Pydantic also returns the submitted value. Later phases will validate
    passwords and OTPs, and those values must not be sent back to the client.
    """
    sanitized: list[dict[str, object]] = []
    for error in errors:
        if not isinstance(error, dict):
            continue
        location = error.get("loc", [])
        sanitized.append(
            {
                "type": str(error.get("type", "value_error")),
                "loc": list(location) if isinstance(location, (list, tuple)) else [str(location)],
                "msg": str(error.get("msg", "Invalid value")),
            }
        )
    return sanitized


def _status_code_name(status_code: int) -> str:
    if status_code == 404:
        return "not_found"
    if status_code == 401:
        return "unauthorized"
    if status_code == 403:
        return "forbidden"
    if status_code == 422:
        return "validation_error"
    if status_code >= 500:
        return "internal_error"
    return "request_error"


def _error_response(status_code: int, code: str, message: str, details: list[dict[str, object]] | None = None) -> JSONResponse:
    body = ErrorResponse(error=ErrorBody(code=code, message=message, details=details))
    return JSONResponse(status_code=status_code, content=body.model_dump(exclude_none=True))


async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
    return _error_response(exc.status_code, exc.code, exc.message)


async def http_error_handler(_request: Request, exc: HTTPException) -> JSONResponse:
    message = exc.detail if isinstance(exc.detail, str) else "Request failed."
    return _error_response(exc.status_code, _status_code_name(exc.status_code), message)


async def validation_error_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    return _error_response(
        422,
        "validation_error",
        "Request validation failed.",
        sanitize_validation_errors(exc.errors()),
    )


async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    # Log the type and traceback for operators. The client gets a fixed message
    # so exception text, which may contain connection details, stays on the server.
    logger.error(
        "unhandled error on %s %s (%s)",
        request.method,
        request.url.path,
        type(exc).__name__,
        exc_info=exc,
    )
    return _error_response(500, "internal_error", "An unexpected error occurred.")


def register_exception_handlers(application: FastAPI) -> None:
    application.add_exception_handler(AppError, app_error_handler)
    application.add_exception_handler(HTTPException, http_error_handler)
    application.add_exception_handler(RequestValidationError, validation_error_handler)
    application.add_exception_handler(Exception, unhandled_error_handler)
