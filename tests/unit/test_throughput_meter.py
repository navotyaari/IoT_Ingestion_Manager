from dataclasses import dataclass
from datetime import datetime, timezone

import pytest

from app.services.throughput import ThroughputMeter

pytestmark = pytest.mark.unit


@dataclass(frozen=True)
class _ThroughputCfg:
    window_seconds: int = 60


@dataclass(frozen=True)
class _Cfg:
    throughput: _ThroughputCfg = _ThroughputCfg()


class _FakeThroughputRepo:
    def __init__(self, count: int = 0) -> None:
        self.recorded: list[int] = []
        self.prune_calls: int = 0
        self._count = count

    async def record(self, *, server_ts_ms: int) -> None:
        self.recorded.append(server_ts_ms)

    async def count_in_window(self, *, now_ms: int, window_s: int) -> int:
        self.prune_calls += 1
        return self._count


async def test_record_delegates_to_repo() -> None:
    repo = _FakeThroughputRepo()
    meter = ThroughputMeter(config=_Cfg(), repo=repo)

    await meter.record(server_ts_ms=1234)
    assert repo.recorded == [1234]


async def test_rate_divides_count_by_window() -> None:
    repo = _FakeThroughputRepo(count=120)
    meter = ThroughputMeter(config=_Cfg(), repo=repo)
    now = datetime(2026, 12, 22, 12, 0, 0, tzinfo=timezone.utc)

    rate = await meter.rate(now=now)
    assert rate == 2.0


async def test_rate_triggers_prune_on_read() -> None:
    repo = _FakeThroughputRepo(count=0)
    meter = ThroughputMeter(config=_Cfg(), repo=repo)
    now = datetime(2026, 12, 22, 12, 0, 0, tzinfo=timezone.utc)

    await meter.rate(now=now)
    assert repo.prune_calls == 1


async def test_sample_count_returns_raw_count() -> None:
    repo = _FakeThroughputRepo(count=7)
    meter = ThroughputMeter(config=_Cfg(), repo=repo)
    now = datetime(2026, 12, 22, 12, 0, 0, tzinfo=timezone.utc)

    assert await meter.sample_count(now=now) == 7
