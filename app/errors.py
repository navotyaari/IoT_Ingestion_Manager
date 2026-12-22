import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)


class DomainError(Exception):
    status_code: int = 500
    code: str = "internal_error"

    def __init__(
        self,
        message: str = "",
        *,
        code: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message or self.__class__.__name__)
        self.message = message or self.__class__.__name__
        self._code_override = code
        self.details: dict[str, Any] = details or {}

    @property
    def rendered_code(self) -> str:
        return self._code_override or self.code


class UnknownWorker(DomainError):
    status_code = 404
    code = "worker_not_found"


class UnknownSensor(DomainError):
    status_code = 404
    code = "sensor_not_found"


class InvalidTimestamp(DomainError):
    status_code = 400
    code = "invalid_timestamp"


class SkewOutOfBounds(DomainError):
    status_code = 400
    code = "timestamp_skew"


class InvalidRange(DomainError):
    status_code = 400
    code = "invalid_range"


class InvalidPayload(DomainError):
    status_code = 400
    code = "invalid_payload"


class PayloadTooLarge(DomainError):
    status_code = 413
    code = "payload_too_large"


class RedisUnavailable(DomainError):
    status_code = 503
    code = "redis_unavailable"


def _render(status: int, code: str, message: str, details: dict[str, Any]) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={"error": code, "message": message, "details": details},
    )


def _log_error(
    request: Request, *, status_code: int, code: str, details: dict[str, Any]
) -> None:
    log_fn = logger.error if status_code >= 500 else logger.warning
    log_fn(
        "http error %s %s -> %d %s details=%s",
        request.method,
        request.url.path,
        status_code,
        code,
        details,
    )


async def _domain_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, DomainError)
    _log_error(
        request,
        status_code=exc.status_code,
        code=exc.rendered_code,
        details=exc.details,
    )
    return _render(exc.status_code, exc.rendered_code, exc.message, exc.details)


async def _validation_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    details = {"errors": exc.errors()}
    _log_error(request, status_code=400, code="invalid_body", details=details)
    return _render(400, "invalid_body", "request body did not validate", details)


async def _redis_unavailable_handler(request: Request, exc: Exception) -> JSONResponse:
    # Any raw Redis connection failure surfaces as the documented 503 shape.
    details = {"cause": str(exc)}
    _log_error(request, status_code=503, code="redis_unavailable", details=details)
    return _render(503, "redis_unavailable", "redis is unavailable", details)


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainError, _domain_handler)
    app.add_exception_handler(RequestValidationError, _validation_handler)

    try:
        from redis.exceptions import RedisError

        app.add_exception_handler(RedisError, _redis_unavailable_handler)
    except ImportError:
        pass
