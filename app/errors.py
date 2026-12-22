from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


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


async def _domain_handler(_request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, DomainError)
    return _render(exc.status_code, exc.rendered_code, exc.message, exc.details)


async def _validation_handler(_request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    return _render(
        400,
        "invalid_body",
        "request body did not validate",
        {"errors": exc.errors()},
    )


async def _redis_unavailable_handler(_request: Request, exc: Exception) -> JSONResponse:
    # Any raw Redis connection failure surfaces as the documented 503 shape.
    return _render(503, "redis_unavailable", "redis is unavailable", {"cause": str(exc)})


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainError, _domain_handler)
    app.add_exception_handler(RequestValidationError, _validation_handler)

    try:
        from redis.exceptions import RedisError

        app.add_exception_handler(RedisError, _redis_unavailable_handler)
    except ImportError:
        pass
