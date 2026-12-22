import json

import pytest

from app.repos.readings import ReadingsRepo

pytestmark = pytest.mark.integration


async def test_add_persists_blob_with_timestamp_as_score(redis_client) -> None:
    repo = ReadingsRepo(redis_client)

    await repo.add(
        sensor_id="s1",
        timestamp_ms=1_700_000_000_000,
        server_ts_ms=1_700_000_000_500,
        readings={"temp": 21.5},
        metadata={"location": "lab"},
    )

    raw = await redis_client.zrange("sensor:s1:readings", 0, -1, withscores=True)
    assert len(raw) == 1
    member, score = raw[0]
    assert score == 1_700_000_000_000
    blob = json.loads(member)
    assert blob["readings"] == {"temp": 21.5}
    assert blob["metadata"] == {"location": "lab"}
    assert blob["timestamp"] == 1_700_000_000_000
    assert blob["server_timestamp"] == 1_700_000_000_500
    assert "_id" in blob


async def test_range_inclusive_bounds(redis_client) -> None:
    repo = ReadingsRepo(redis_client)

    for timestamp_ms in (100, 200, 300, 400):
        await repo.add(
            sensor_id="s1",
            timestamp_ms=timestamp_ms,
            server_ts_ms=timestamp_ms,
            readings={"v": timestamp_ms},
            metadata={},
        )

    picked = await repo.range("s1", 200, 300)
    assert sorted(r["timestamp"] for r in picked) == [200, 300]


async def test_latest_returns_newest_first(redis_client) -> None:
    repo = ReadingsRepo(redis_client)

    for timestamp_ms in (100, 200, 300):
        await repo.add(
            sensor_id="s1",
            timestamp_ms=timestamp_ms,
            server_ts_ms=timestamp_ms,
            readings={"v": timestamp_ms},
            metadata={},
        )

    newest = await repo.latest("s1", 2)
    assert [r["timestamp"] for r in newest] == [300, 200]


async def test_duplicate_payload_is_stored_twice_via_uuid(redis_client) -> None:
    repo = ReadingsRepo(redis_client)

    for _ in range(2):
        await repo.add(
            sensor_id="s1",
            timestamp_ms=1000,
            server_ts_ms=1000,
            readings={"x": 1},
            metadata={"y": 2},
        )

    stored = await redis_client.zrange("sensor:s1:readings", 0, -1)
    assert len(stored) == 2


async def test_range_on_unknown_sensor_is_empty(redis_client) -> None:
    repo = ReadingsRepo(redis_client)
    assert await repo.range("nope", 0, 10_000_000) == []
