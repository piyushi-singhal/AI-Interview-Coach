from contextvars import ContextVar
from typing import Any

import structlog
from fastapi import Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

# Context variable for request ID tracking
request_id_ctx: ContextVar[str] = ContextVar("request_id", default="")

logger = structlog.get_logger("errors")


class AppError(Exception):
    """Base application exception supporting the standard error envelope."""

    def __init__(
        self,
        code: str,
        http_status: int = status.HTTP_400_BAD_REQUEST,
        message: str = "An error occurred",
        details: dict[str, Any] | list[Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.http_status = http_status
        self.message = message
        self.details = details or {}


class BadRequestError(AppError):
    def __init__(self, message: str = "Bad request", details: dict[str, Any] | None = None) -> None:
        super().__init__(
            code="bad_request",
            http_status=status.HTTP_400_BAD_REQUEST,
            message=message,
            details=details,
        )


class UnauthorizedError(AppError):
    def __init__(self, message: str = "Unauthorized", code: str = "unauthorized") -> None:
        super().__init__(
            code=code,
            http_status=status.HTTP_401_UNAUTHORIZED,
            message=message,
        )


class InvalidCredentialsError(AppError):
    def __init__(self, message: str = "Invalid email or password") -> None:
        super().__init__(
            code="invalid_credentials",
            http_status=status.HTTP_401_UNAUTHORIZED,
            message=message,
        )


class ForbiddenPhaseError(AppError):
    def __init__(self, message: str = "Action not permitted in the current state") -> None:
        super().__init__(
            code="forbidden_phase",
            http_status=status.HTTP_403_FORBIDDEN,
            message=message,
        )


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found") -> None:
        super().__init__(
            code="not_found",
            http_status=status.HTTP_404_NOT_FOUND,
            message=message,
        )


class ConflictError(AppError):
    def __init__(
        self,
        code: str = "conflict_state",
        message: str = "State conflict",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            code=code,
            http_status=status.HTTP_409_CONFLICT,
            message=message,
            details=details,
        )


class PayloadTooLargeError(AppError):
    def __init__(self, message: str = "Payload too large") -> None:
        super().__init__(
            code="payload_too_large",
            http_status=413,
            message=message,
        )


class UnsupportedAudioTypeError(AppError):
    def __init__(self, message: str = "Unsupported audio type") -> None:
        super().__init__(
            code="unsupported_audio_type",
            http_status=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            message=message,
        )


class RateLimitedError(AppError):
    def __init__(self, message: str = "Rate limit exceeded. Please try again shortly.") -> None:
        super().__init__(
            code="rate_limited",
            http_status=status.HTTP_429_TOO_MANY_REQUESTS,
            message=message,
        )


class LLMUnavailableError(AppError):
    def __init__(self, message: str = "Upstream LLM provider is currently unavailable") -> None:
        super().__init__(
            code="llm_unavailable",
            http_status=status.HTTP_502_BAD_GATEWAY,
            message=message,
        )


class LLMSchemaFailureError(AppError):
    def __init__(self, message: str = "LLM output failed schema validation after repairs") -> None:
        super().__init__(
            code="llm_schema_failure",
            http_status=status.HTTP_502_BAD_GATEWAY,
            message=message,
        )


class BudgetExhaustedError(AppError):
    def __init__(self, message: str = "Global LLM daily call budget exhausted") -> None:
        super().__init__(
            code="llm_budget_exhausted",
            http_status=status.HTTP_503_SERVICE_UNAVAILABLE,
            message=message,
        )


class DatabaseUnavailableError(AppError):
    def __init__(self, message: str = "Database connection unavailable") -> None:
        super().__init__(
            code="db_unavailable",
            http_status=status.HTTP_503_SERVICE_UNAVAILABLE,
            message=message,
        )


class AppValidationError(AppError):
    def __init__(self, message: str = "Request validation failed", details: Any = None) -> None:
        super().__init__(
            code="validation_error",
            http_status=422,
            message=message,
            details=details,
        )


class EmailTakenError(ConflictError):
    def __init__(self) -> None:
        super().__init__(code="email_taken", message="An account with this email already exists")


class NoEvaluationsError(ConflictError):
    def __init__(self, message: str = "This session has no evaluated answers yet") -> None:
        super().__init__(code="no_evaluations", message=message)


class BlueprintInvalidError(AppError):
    def __init__(
        self, message: str = "Could not generate a valid interview plan. Please retry."
    ) -> None:
        super().__init__(
            code="blueprint_invalid", http_status=status.HTTP_502_BAD_GATEWAY, message=message
        )


class AudioTooLargeError(AppError):
    def __init__(self, message: str = "Audio file is too large") -> None:
        super().__init__(code="audio_too_large", http_status=413, message=message)


class NotConfiguredError(AppError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(code=code, http_status=status.HTTP_501_NOT_IMPLEMENTED, message=message)


class STTFailedError(AppError):
    def __init__(
        self, message: str = "Speech transcription failed. Please retry or type your answer."
    ) -> None:
        super().__init__(
            code="stt_failed", http_status=status.HTTP_502_BAD_GATEWAY, message=message
        )


def format_error_response(
    code: str,
    message: str,
    details: Any = None,
    http_status: int = status.HTTP_400_BAD_REQUEST,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    req_id = request_id_ctx.get("")
    content = {
        "error": {
            "code": code,
            "message": message,
            "details": details if details is not None else {},
            "request_id": req_id,
        }
    }
    return JSONResponse(status_code=http_status, content=content, headers=headers)


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    logger.warning(
        "app_error",
        code=exc.code,
        status=exc.http_status,
        message=exc.message,
        path=request.url.path,
    )
    return format_error_response(
        code=exc.code,
        message=exc.message,
        details=exc.details,
        http_status=exc.http_status,
    )


async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    logger.info("validation_error", path=request.url.path)
    return format_error_response(
        code="validation_error",
        message="Request validation failed",
        details=[
            {"loc": list(e.get("loc", ())), "msg": e.get("msg", ""), "type": e.get("type", "")}
            for e in exc.errors()
        ],
        http_status=422,
    )


async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    code_map = {
        400: "bad_request",
        401: "unauthorized",
        403: "forbidden",
        404: "not_found",
        405: "method_not_allowed",
        409: "conflict_state",
        413: "payload_too_large",
        415: "unsupported_audio_type",
        429: "rate_limited",
        500: "internal_error",
        502: "bad_gateway",
        503: "service_unavailable",
    }
    code = code_map.get(exc.status_code, "http_error")
    return format_error_response(
        code=code,
        message=str(exc.detail),
        details={},
        http_status=exc.status_code,
        headers=getattr(exc, "headers", None),
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception(
        "unhandled_server_error",
        error_type=type(exc).__name__,
        path=request.url.path,
        method=request.method,
    )
    return format_error_response(
        code="internal_error",
        message="An unexpected internal server error occurred",
        details={},
        http_status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
