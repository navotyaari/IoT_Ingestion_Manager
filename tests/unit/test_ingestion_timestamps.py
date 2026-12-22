from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import pytest

from app.errors import InvalidTimestamp, SkewOutOfBounds
from app.services.ingestion import IngestionService, parse_timestamp, validate_skew

pytestmark = pytest.mark.unit


@dataclass(frozen=True)
class _TimestampsCfg:
    skew_future_minutes: int = 5
    skew_past_hours: int = 24


@dataclass(frozen=True)
class _Cfg:
    timestamps: _TimestampsCfg = _TimestampsCfg()


class _FakeSensorsRepo:
    def __init__(self) -> None:
        self._known: set[str] = set()

    async def add_if_absent(self, sensor_id: str) -> None:
        self._known.add(sensor_id)

    async def exists(self, sensor_id: str) -> bool:
        return sensor_id in self._known


class _FakeReadingsRepo:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    async def add(self, **kwargs) -> None:
        self.calls.append(kwargs)


class _FakeThroughputMeter:
    def __init__(self) -> None:
        self.recorded: list[int] = []

    async def record(self, server_ts_ms: int) -> None:
        self.recorded.append(server_ts_ms)


def test_parse_timestamp_accepts_z() -> None:
    parsed = parse_timestamp("2026-12-22T11:34:17Z")
    assert parsed == datetime(2026, 12, 22, 11, 34, 17, tzinfo=timezone.utc)


def test_parse_timestamp_accepts_offset() -> None:
    parsed = parse_timestamp("2026-12-22T11:34:17+00:00")
    assert parsed.tzinfo is not None


def test_parse_timestamp_rejects_naive() -> None:
    with pytest.raises(InvalidTimestamp):
        parse_timestamp("2026-12-22T11:34:17")


def test_validate_skew_rejects_future_beyond_limit() -> None:
    now = datetime(2026, 12, 22, 12, 0, 0, tzinfo=timezone.utc)
    cfg = _TimestampsCfg()
    with pytest.raises(SkewOutOfBounds):
        validate_skew(now + timedelta(minutes=6), now, cfg)


def test_validate_skew_rejects_past_beyond_limit() -> None:
    now = datetime(2026, 12, 22, 12, 0, 0, tzinfo=timezone.utc)
    cfg = _TimestampsCfg()
    with pytest.raises(SkewOutOfBounds):
        validate_skew(now - timedelta(hours=25), now, cfg)


def test_validate_skew_allows_within_future() -> None:
    now = datetime(2026, 12, 22, 12, 0, 0, tzinfo=timezone.utc)
    cfg = _TimestampsCfg()
    validate_skew(now + timedelta(minutes=4), now, cfg)


def test_validate_skew_allows_within_past() -> None:
    now = datetime(2026, 12, 22, 12, 0, 0, tzinfo=timezone.utc)
    cfg = _TimestampsCfg()
    validate_skew(now - timedelta(hours=23), now, cfg)


async def test_ingest_auto_registers_sensor_on_first_post() -> None:
    sensors = _FakeSensorsRepo()
    readings = _FakeReadingsRepo()
    meter = _FakeThroughputMeter()
    service = IngestionService(
        config=_Cfg(), sensors_repo=sensors, readings_repo=readings, throughput_meter=meter
    )

    assert await sensors.exists("sensor-7") is False

    now = datetime(2026, 12, 22, 12, 0, 0, tzinfo=timezone.utc)
    await service.ingest(
        {
            "sensor_id": "sensor-7",
            "timestamp": "2026-12-22T11:59:30Z",
            "readings": {"temp": 21.0},
            "metadata": {"loc": "lab"},
        },
        now=now,
    )

    assert await sensors.exists("sensor-7") is True
    assert len(readings.calls) == 1
    assert readings.calls[0]["sensor_id"] == "sensor-7"
    assert len(meter.recorded) == 1
