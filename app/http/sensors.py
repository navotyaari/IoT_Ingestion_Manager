from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query, status

from app.config import Config
from app.errors import InvalidPayload, InvalidRange, UnknownSensor
from app.http.deps import (
    get_config,
    get_ingestion,
    get_readings_repo,
    get_sensors_repo,
)
from app.models.reading import ReadingIn, ReadingOut
from app.services.ingestion import IngestionService, parse_timestamp

router = APIRouter(prefix="/api/v1", tags=["sensors"])


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _iso_z(timestamp_ms: int) -> str:
    return (
        datetime.fromtimestamp(timestamp_ms / 1000, tz=timezone.utc)
        .isoformat()
        .replace("+00:00", "Z")
    )


def _blob_to_reading_out(blob: dict[str, Any], *, sensor_id: str) -> dict[str, Any]:
    return {
        "sensor_id": sensor_id,
        "timestamp": _iso_z(blob["timestamp"]),
        "readings": blob["readings"],
        "metadata": blob["metadata"],
        "server_timestamp": _iso_z(blob["server_timestamp"]),
    }


@router.post("/sensors/data", status_code=status.HTTP_201_CREATED, response_model=ReadingOut)
async def ingest_reading(
    payload: ReadingIn,
    service: IngestionService = Depends(get_ingestion),
) -> dict[str, Any]:
    return await service.ingest(payload.model_dump(), now=_now_utc())


@router.get("/sensors")
async def list_sensors(sensors_repo=Depends(get_sensors_repo)) -> list[str]:
    return await sensors_repo.list_all()


def _validate_limit(limit: int | None, config: Config) -> int:
    effective = config.readings.default_limit if limit is None else limit
    if effective < 1 or effective > config.readings.max_limit:
        raise InvalidPayload(
            f"limit must be between 1 and {config.readings.max_limit}",
            code="limit_out_of_range",
            details={"limit": limit},
        )
    return effective


@router.get("/sensors/{sensor_id}/data")
async def latest_readings(
    sensor_id: str,
    limit: int | None = Query(default=None),
    config: Config = Depends(get_config),
    sensors_repo=Depends(get_sensors_repo),
    readings_repo=Depends(get_readings_repo),
) -> list[dict[str, Any]]:
    effective_limit = _validate_limit(limit, config)
    if not await sensors_repo.exists(sensor_id):
        raise UnknownSensor(f"unknown sensor: {sensor_id}")
    blobs = await readings_repo.latest(sensor_id, effective_limit)
    return [_blob_to_reading_out(blob, sensor_id=sensor_id) for blob in blobs]


@router.get("/sensors/{sensor_id}/data/range")
async def readings_in_range(
    sensor_id: str,
    from_: str = Query(..., alias="from"),
    to: str = Query(...),
    config: Config = Depends(get_config),
    sensors_repo=Depends(get_sensors_repo),
    readings_repo=Depends(get_readings_repo),
) -> list[dict[str, Any]]:
    from_ts = parse_timestamp(from_)
    to_ts = parse_timestamp(to)
    if from_ts > to_ts:
        raise InvalidRange("'from' must be <= 'to'", details={"from": from_, "to": to})
    window_seconds = (to_ts - from_ts).total_seconds()
    if window_seconds > config.readings.max_window_hours * 3600:
        raise InvalidRange(
            f"range window must not exceed {config.readings.max_window_hours} hours",
            details={"from": from_, "to": to},
        )
    if not await sensors_repo.exists(sensor_id):
        raise UnknownSensor(f"unknown sensor: {sensor_id}")
    from_ms = int(from_ts.timestamp() * 1000)
    to_ms = int(to_ts.timestamp() * 1000)
    blobs = await readings_repo.range(sensor_id, from_ms, to_ms)
    return [_blob_to_reading_out(blob, sensor_id=sensor_id) for blob in blobs]
