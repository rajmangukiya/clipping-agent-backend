"""Maps every exception to an ErrorResponse; routers never catch errors."""

import logging
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from clipping_agent.clients.captions.exceptions import CaptionError
from clipping_agent.clients.downloader.exceptions import DownloadError, SourceRejected
from clipping_agent.clients.face_detection.exceptions import FaceDetectionError
from clipping_agent.clients.llm.exceptions import LLMError
from clipping_agent.clients.media.exceptions import MediaError
from clipping_agent.clients.speech_to_text.exceptions import SpeechToTextError
from clipping_agent.clients.storage.exceptions import StorageError, StorageFileNotFound
from clipping_agent.config import get_settings
from clipping_agent.exceptions import AppError
from clipping_agent.schemas import ErrorDetail, ErrorResponse

logger = logging.getLogger(__name__)

ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    "4XX": {"model": ErrorResponse, "description": "Client error"},
    "5XX": {"model": ErrorResponse, "description": "Server error"},
}


def error_response(
    status: int,
    error_code: str,
    message: str,
    details: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(error_code=error_code, error=ErrorDetail(message=message, details=details or {}))
    return JSONResponse(status_code=status, content=body.model_dump(mode="json"), headers=headers)


def _where(request: Request) -> str:
    return f"{request.method} {request.url.path}"


def _debug_details(exc: Exception) -> dict[str, Any]:
    """Raw exception details, only when DEBUG=true."""
    if not get_settings().debug:
        return {}
    return {"exception": type(exc).__name__, "reason": str(exc)}


def _log_server_error(request: Request, exc: Exception, status: int) -> None:
    if status >= 500:
        logger.error("%s failed with %s", _where(request), status, exc_info=exc)


async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
    _log_server_error(request, exc, exc.status_code)
    return error_response(exc.status_code, exc.error_code, exc.message, exc.details)


async def handle_storage_error(request: Request, exc: StorageError) -> JSONResponse:
    details = {"operation": exc.operation, "key": exc.key}
    if isinstance(exc, StorageFileNotFound):
        # The DB points at a file that storage does not have.
        return error_response(HTTPStatus.NOT_FOUND, "STORAGE_FILE_NOT_FOUND", str(exc), details)
    _log_server_error(request, exc, HTTPStatus.BAD_GATEWAY)
    return error_response(HTTPStatus.BAD_GATEWAY, "STORAGE_ERROR", str(exc), details)


async def handle_speech_to_text_error(request: Request, exc: SpeechToTextError) -> JSONResponse:
    _log_server_error(request, exc, HTTPStatus.INTERNAL_SERVER_ERROR)
    return error_response(HTTPStatus.INTERNAL_SERVER_ERROR, "SPEECH_TO_TEXT_ERROR", str(exc))


async def handle_llm_error(request: Request, exc: LLMError) -> JSONResponse:
    _log_server_error(request, exc, HTTPStatus.BAD_GATEWAY)
    return error_response(HTTPStatus.BAD_GATEWAY, "LLM_ERROR", str(exc))


async def handle_caption_error(request: Request, exc: CaptionError) -> JSONResponse:
    _log_server_error(request, exc, HTTPStatus.INTERNAL_SERVER_ERROR)
    return error_response(HTTPStatus.INTERNAL_SERVER_ERROR, "CAPTION_ERROR", str(exc))


async def handle_face_detection_error(request: Request, exc: FaceDetectionError) -> JSONResponse:
    _log_server_error(request, exc, HTTPStatus.INTERNAL_SERVER_ERROR)
    return error_response(HTTPStatus.INTERNAL_SERVER_ERROR, "FACE_DETECTION_ERROR", str(exc))


async def handle_media_error(request: Request, exc: MediaError) -> JSONResponse:
    _log_server_error(request, exc, HTTPStatus.INTERNAL_SERVER_ERROR)
    return error_response(HTTPStatus.INTERNAL_SERVER_ERROR, "MEDIA_ERROR", str(exc))


async def handle_download_error(request: Request, exc: DownloadError) -> JSONResponse:
    if isinstance(exc, SourceRejected):
        return error_response(HTTPStatus.UNPROCESSABLE_ENTITY, "SOURCE_REJECTED", str(exc))
    _log_server_error(request, exc, HTTPStatus.BAD_GATEWAY)
    return error_response(HTTPStatus.BAD_GATEWAY, "DOWNLOAD_ERROR", str(exc))


async def handle_database_error(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    if isinstance(exc, OperationalError):  # cannot connect, connection dropped, timeout
        status, code, message = HTTPStatus.SERVICE_UNAVAILABLE, "DATABASE_UNAVAILABLE", "Database is unavailable"
    else:
        status, code, message = HTTPStatus.INTERNAL_SERVER_ERROR, "DATABASE_ERROR", "Database query failed"
    _log_server_error(request, exc, status)
    return error_response(status, code, f"{message} while handling {_where(request)}", _debug_details(exc))


async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = [
        {
            "location": ".".join(str(part) for part in error["loc"]),
            "message": error["msg"],
            "type": error["type"],
        }
        for error in exc.errors()
    ]
    summary = "; ".join(f"{e['location']}: {e['message']}" for e in errors)
    return error_response(
        HTTPStatus.UNPROCESSABLE_ENTITY,
        "VALIDATION_ERROR",
        f"Invalid request: {summary}",
        {"errors": errors},
    )


async def handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    if exc.status_code == HTTPStatus.NOT_FOUND:
        code, message = "ROUTE_NOT_FOUND", f"No endpoint matches {_where(request)}"
    elif exc.status_code == HTTPStatus.METHOD_NOT_ALLOWED:
        code, message = "METHOD_NOT_ALLOWED", f"{request.method} is not allowed on {request.url.path}"
    else:
        try:
            code = HTTPStatus(exc.status_code).name
        except ValueError:
            code = "HTTP_ERROR"
        message = str(exc.detail)
    return error_response(exc.status_code, code, message, headers=getattr(exc, "headers", None))


async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    return error_response(
        HTTPStatus.INTERNAL_SERVER_ERROR,
        "INTERNAL_ERROR",
        f"Unexpected error while handling {_where(request)}",
        _debug_details(exc),
    )


def register_error_handlers(app: FastAPI) -> None:
    # The most specific class that matches an exception wins.
    app.add_exception_handler(AppError, handle_app_error)
    app.add_exception_handler(StorageError, handle_storage_error)
    app.add_exception_handler(SpeechToTextError, handle_speech_to_text_error)
    app.add_exception_handler(LLMError, handle_llm_error)
    app.add_exception_handler(MediaError, handle_media_error)
    app.add_exception_handler(FaceDetectionError, handle_face_detection_error)
    app.add_exception_handler(CaptionError, handle_caption_error)
    app.add_exception_handler(DownloadError, handle_download_error)
    app.add_exception_handler(SQLAlchemyError, handle_database_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(StarletteHTTPException, handle_http_exception)
    app.add_exception_handler(Exception, handle_unexpected_error)
