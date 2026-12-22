from __future__ import annotations

import argparse
import logging
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import Config, load_config
from app.errors import register_error_handlers

logger = logging.getLogger(__name__)
from app.http import health as health_router
from app.http import metrics as metrics_router
from app.http import scaling as scaling_router
from app.http import sensors as sensors_router
from app.http import workers as workers_router
from app.repos.readings import ReadingsRepo
from app.repos.sensors import SensorsRepo
from app.repos.throughput import ThroughputRepo
from app.repos.workers import WorkersRepo
from app.services.ingestion import IngestionService
from app.services.scaling import ScalingService
from app.services.throughput import ThroughputMeter
from app.services.workers import WorkerService


def _payload_too_large_response() -> JSONResponse:
    return JSONResponse(
        status_code=413,
        content={
            "error": "payload_too_large",
            "message": "request body exceeds configured maximum",
            "details": {},
        },
    )


class BodySizeLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, *, max_bytes: int) -> None:
        super().__init__(app)
        self._max_bytes = max_bytes

    async def dispatch(self, request: Request, call_next):
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                declared = int(content_length)
            except ValueError:
                declared = None
            if declared is not None and declared > self._max_bytes:
                logger.warning(
                    "http error %s %s -> 413 payload_too_large details=%s",
                    request.method,
                    request.url.path,
                    {"content_length": declared, "max_bytes": self._max_bytes},
                )
                return _payload_too_large_response()

        body = await request.body()
        if len(body) > self._max_bytes:
            logger.warning(
                "http error %s %s -> 413 payload_too_large details=%s",
                request.method,
                request.url.path,
                {"body_bytes": len(body), "max_bytes": self._max_bytes},
            )
            return _payload_too_large_response()

        async def receive() -> dict:
            return {"type": "http.request", "body": body, "more_body": False}

        request._receive = receive  # starlette replay body once already consumed
        return await call_next(request)


def _build_state(app: FastAPI, config: Config) -> None:
    import redis.asyncio as redis_async

    redis_client = redis_async.from_url(
        config.redis.url, db=config.redis.db, decode_responses=False
    )
    sensors_repo = SensorsRepo(redis_client)
    readings_repo = ReadingsRepo(redis_client)
    workers_repo = WorkersRepo(redis_client)
    throughput_repo = ThroughputRepo(redis_client)

    throughput_meter = ThroughputMeter(config=config, repo=throughput_repo)
    ingestion_service = IngestionService(
        config=config,
        sensors_repo=sensors_repo,
        readings_repo=readings_repo,
        throughput_meter=throughput_meter,
    )
    worker_service = WorkerService(config=config, workers_repo=workers_repo)
    scaling_service = ScalingService()

    app.state.config = config
    app.state.redis = redis_client
    app.state.sensors_repo = sensors_repo
    app.state.readings_repo = readings_repo
    app.state.workers_repo = workers_repo
    app.state.throughput_repo = throughput_repo
    app.state.ingestion_service = ingestion_service
    app.state.worker_service = worker_service
    app.state.throughput_meter = throughput_meter
    app.state.scaling_service = scaling_service


def create_app(config: Config) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        _build_state(app, config)
        try:
            yield
        finally:
            await app.state.redis.aclose()

    app = FastAPI(title="IoT Data Ingestion & Microservice Manager", lifespan=lifespan)
    app.add_middleware(BodySizeLimitMiddleware, max_bytes=config.http.max_body_kb * 1024)
    register_error_handlers(app)
    app.include_router(sensors_router.router)
    app.include_router(workers_router.router)
    app.include_router(scaling_router.router)
    app.include_router(metrics_router.router)
    app.include_router(health_router.router)
    return app


def main() -> None:
    parser = argparse.ArgumentParser(prog="app")
    parser.add_argument("--config", required=True, help="Path to TOML config file")
    args = parser.parse_args()

    config = load_config(Path(args.config))
    app = create_app(config)
    uvicorn.run(
        app,
        host=config.app.host,
        port=config.app.port,
        log_level=config.app.log_level.lower(),
    )


if __name__ == "__main__":
    main()
