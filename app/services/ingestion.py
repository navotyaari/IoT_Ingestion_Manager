from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from app.errors import InvalidPayload, InvalidTimestamp, SkewOutOfBounds


def parse_timestamp(value: str) -> datetime:
    # Normalize trailing "Z" (UTC) because fromisoformat only supports it from 3.11.
    normalized = value.replace("Z", "+00:00") if value.endswith("Z") else value
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise InvalidTimestamp(f"timestamp is not ISO-8601: {value}") from exc
    if parsed.tzinfo is None:
        raise InvalidTimestamp("timestamp must include timezone offset")
    return parsed.astimezone(timezone.utc)


def validate_skew(client_ts: datetime, now: datetime, timestamps_cfg) -> None:
    future_cap = now + timedelta(minutes=timestamps_cfg.skew_future_minutes)
    past_cap = now - timedelta(hours=timestamps_cfg.skew_past_hours)
    if client_ts > future_cap:
        raise SkewOutOfBounds("client timestamp is too far in the future")
    if client_ts < past_cap:
        raise SkewOutOfBounds("client timestamp is too far in the past")


def _to_ms(timestamp: datetime) -> int:
    return int(timestamp.timestamp() * 1000)


class IngestionService:
    def __init__(self, *, config, sensors_repo, readings_repo, throughput_meter) -> None:
        self._config = config
        self._sensors = sensors_repo
        self._readings = readings_repo
        self._meter = throughput_meter

    async def ingest(self, payload: dict[str, Any], *, now: datetime) -> dict[str, Any]:
        sensor_id = payload.get("sensor_id")
        timestamp_str = payload.get("timestamp")
        readings = payload.get("readings")
        metadata = payload.get("metadata", {})
        if not sensor_id or not isinstance(sensor_id, str):
            raise InvalidPayload("sensor_id is required")
        if not isinstance(readings, dict):
            raise InvalidPayload("readings must be an object")
        if not isinstance(metadata, dict):
            raise InvalidPayload("metadata must be an object")
        if not isinstance(timestamp_str, str):
            raise InvalidTimestamp("timestamp is required")

        client_ts = parse_timestamp(timestamp_str)
        validate_skew(client_ts, now, self._config.timestamps)

        server_ts_ms = _to_ms(now)
        client_ts_ms = _to_ms(client_ts)

        await self._sensors.add_if_absent(sensor_id)
        await self._readings.add(
            sensor_id=sensor_id,
            timestamp_ms=client_ts_ms,
            server_ts_ms=server_ts_ms,
            readings=readings,
            metadata=metadata,
        )
        await self._meter.record(server_ts_ms)

        return {
            "sensor_id": sensor_id,
            "timestamp": client_ts.isoformat().replace("+00:00", "Z"),
            "readings": readings,
            "metadata": metadata,
            "server_timestamp": now.astimezone(timezone.utc)
            .isoformat()
            .replace("+00:00", "Z"),
        }
