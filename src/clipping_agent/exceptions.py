from http import HTTPStatus
from typing import Any


class AppError(Exception):
    """Base for every error the app raises on purpose.

    A subclass fixes the HTTP status and a stable, machine-readable error_code;
    each instance carries a human message (what failed) and optional details.
    error_handlers.py turns it into an ErrorResponse, so routers never catch these.
    """

    status_code: HTTPStatus = HTTPStatus.INTERNAL_SERVER_ERROR
    error_code: str = "INTERNAL_ERROR"

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


# Generic kinds. Features subclass these and set their own error_code.


class BadRequest(AppError):
    status_code = HTTPStatus.BAD_REQUEST
    error_code = "BAD_REQUEST"


class NotFound(AppError):
    status_code = HTTPStatus.NOT_FOUND
    error_code = "NOT_FOUND"


class Conflict(AppError):
    status_code = HTTPStatus.CONFLICT
    error_code = "CONFLICT"


class UnsupportedMediaType(AppError):
    status_code = HTTPStatus.UNSUPPORTED_MEDIA_TYPE
    error_code = "UNSUPPORTED_MEDIA_TYPE"
