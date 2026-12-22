from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from app.errors import InvalidPayload


def _iso_utc(timestamp: datetime) -> str:
    utc = timestamp.astimezone(timezone.utc)
    return utc.isoformat().replace("+00:00", "Z")


def _parse_iso(value: str) -> datetime:
    normalized = value.replace("Z", "+00:00") if value.endswith("Z") else value
    return datetime.fromisoformat(normalized).astimezone(timezone.utc)


def derive_status(worker: dict[str, Any], *, now: datetime, staleness_s: int) -> str:
    last = worker.get("last_heartbeat")
    if not last:
        return "inactive"
    last_ts = _parse_iso(last)
    if now - last_ts <= timedelta(seconds=staleness_s):
        return "active"
    return "inactive"


class WorkerService:
    def __init__(self, *, config, workers_repo) -> None:
        self._config = config
        self._repo = workers_repo

    async def register(self, worker_id: str, *, now: datetime) -> None:
        await self._repo.register(worker_id, registered_at_iso=_iso_utc(now))

    async def heartbeat(self, worker_id: str, *, processed_count: int, now: datetime) -> None:
        if processed_count < 0:
            raise InvalidPayload("processed_count must be >= 0")
        await self._repo.heartbeat(
            worker_id, processed_count=processed_count, last_heartbeat_iso=_iso_utc(now)
        )

    async def deregister(self, worker_id: str) -> None:
        await self._repo.deregister(worker_id)

    async def list_all(self, *, now: datetime) -> list[dict[str, Any]]:
        records = await self._repo.list_all()
        staleness = self._config.workers.staleness_seconds
        for record in records:
            record["status"] = derive_status(record, now=now, staleness_s=staleness)
        return records

    async def count_active(self, *, now: datetime) -> int:
        records = await self._repo.list_all()
        staleness = self._config.workers.staleness_seconds
        return sum(
            1
            for record in records
            if derive_status(record, now=now, staleness_s=staleness) == "active"
        )

    async def count_registered(self) -> int:
        return len(await self._repo.list_all())
