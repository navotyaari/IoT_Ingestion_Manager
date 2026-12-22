from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import pytest

from app.errors import InvalidPayload, UnknownWorker
from app.services.workers import WorkerService

pytestmark = pytest.mark.unit


@dataclass(frozen=True)
class _WorkersCfg:
    staleness_seconds: int = 30
    min: int = 1
    max: int = 10
    scale_up_per_worker: int = 1500
    scale_down_per_worker: int = 1000


@dataclass(frozen=True)
class _Cfg:
    workers: _WorkersCfg = _WorkersCfg()


class _FakeWorkersRepo:
    def __init__(self) -> None:
        self._records: dict[str, dict] = {}

    async def register(self, worker_id: str, *, registered_at_iso: str) -> None:
        self._records[worker_id] = {
            "worker_id": worker_id,
            "registered_at": registered_at_iso,
            "last_heartbeat": None,
            "processed_count": 0,
        }

    async def heartbeat(self, worker_id, *, processed_count, last_heartbeat_iso) -> None:
        if worker_id not in self._records:
            raise UnknownWorker(f"unknown worker: {worker_id}")
        self._records[worker_id]["processed_count"] = processed_count
        self._records[worker_id]["last_heartbeat"] = last_heartbeat_iso

    async def deregister(self, worker_id: str) -> None:
        if worker_id not in self._records:
            raise UnknownWorker(f"unknown worker: {worker_id}")
        del self._records[worker_id]

    async def list_all(self) -> list[dict]:
        return [dict(record) for record in self._records.values()]


def _now() -> datetime:
    return datetime(2026, 12, 22, 12, 0, 0, tzinfo=timezone.utc)


async def test_count_active_counts_only_recent_heartbeats() -> None:
    repo = _FakeWorkersRepo()
    now = _now()
    cfg = _Cfg()
    service = WorkerService(config=cfg, workers_repo=repo)

    await repo.register("recent", registered_at_iso=(now - timedelta(minutes=10)).isoformat())
    await repo.heartbeat(
        "recent", processed_count=10, last_heartbeat_iso=(now - timedelta(seconds=5)).isoformat()
    )
    await repo.register("edge", registered_at_iso=(now - timedelta(minutes=10)).isoformat())
    await repo.heartbeat(
        "edge", processed_count=5, last_heartbeat_iso=(now - timedelta(seconds=25)).isoformat()
    )
    await repo.register("stale", registered_at_iso=(now - timedelta(minutes=10)).isoformat())
    await repo.heartbeat(
        "stale", processed_count=3, last_heartbeat_iso=(now - timedelta(minutes=5)).isoformat()
    )

    assert await service.count_active(now=now) == 2


async def test_worker_without_heartbeat_is_inactive() -> None:
    repo = _FakeWorkersRepo()
    now = _now()
    service = WorkerService(config=_Cfg(), workers_repo=repo)
    await repo.register("w1", registered_at_iso=now.isoformat())

    records = await service.list_all(now=now)
    assert records[0]["status"] == "inactive"


async def test_heartbeat_rejects_negative_processed_count() -> None:
    repo = _FakeWorkersRepo()
    service = WorkerService(config=_Cfg(), workers_repo=repo)
    await repo.register("w1", registered_at_iso=_now().isoformat())

    with pytest.raises(InvalidPayload):
        await service.heartbeat("w1", processed_count=-1, now=_now())


async def test_heartbeat_accepts_zero_and_positive() -> None:
    repo = _FakeWorkersRepo()
    service = WorkerService(config=_Cfg(), workers_repo=repo)
    await repo.register("w1", registered_at_iso=_now().isoformat())

    await service.heartbeat("w1", processed_count=0, now=_now())
    await service.heartbeat("w1", processed_count=10, now=_now())
    records = await service.list_all(now=_now())
    assert records[0]["processed_count"] == 10
