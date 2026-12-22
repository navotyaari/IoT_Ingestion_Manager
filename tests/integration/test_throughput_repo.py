import pytest

from app.repos.throughput import ThroughputRepo

pytestmark = pytest.mark.integration


async def test_record_adds_entry_with_score(redis_client) -> None:
    repo = ThroughputRepo(redis_client)

    await repo.record(server_ts_ms=1_700_000_000_000)

    raw = await redis_client.zrange("throughput", 0, -1, withscores=True)
    assert len(raw) == 1
    _, score = raw[0]
    assert score == 1_700_000_000_000


async def test_count_in_window_returns_entries_within_window(redis_client) -> None:
    repo = ThroughputRepo(redis_client)
    now_ms = 10_000
    window_s = 10

    for timestamp_ms in (500, 1_000, 5_000, 9_999, 10_000):
        await repo.record(server_ts_ms=timestamp_ms)

    count = await repo.count_in_window(now_ms=now_ms, window_s=window_s)
    # cutoff = now_ms - window_s*1000 = 0; all 5 scores are >= 0, so all 5 count.
    assert count == 5


async def test_count_in_window_prunes_stale_entries(redis_client) -> None:
    repo = ThroughputRepo(redis_client)
    now_ms = 100_000
    window_s = 10

    for timestamp_ms in (100, 200, 300, 95_000, 99_000):
        await repo.record(server_ts_ms=timestamp_ms)

    await repo.count_in_window(now_ms=now_ms, window_s=window_s)

    total = await redis_client.zcard("throughput")
    assert total == 2
