from __future__ import annotations

from typing import Any

from app.errors import UnknownWorker
from app.repos.keys import worker_hash_key, workers_set_key


def _decode_hash(raw: dict[bytes, bytes]) -> dict[str, str]:
    return {k.decode(): v.decode() for k, v in raw.items()}


class WorkersRepo:
    def __init__(self, redis) -> None:
        self._redis = redis

    async def register(self, worker_id: str, *, registered_at_iso: str) -> None:
        # Truly idempotent: re-register must not clobber registered_at,
        # processed_count, or last_heartbeat on an already-known worker.
        await self._redis.sadd(workers_set_key(), worker_id)
        hash_key = worker_hash_key(worker_id)
        await self._redis.hsetnx(hash_key, "registered_at", registered_at_iso)
        await self._redis.hsetnx(hash_key, "processed_count", "0")

    async def heartbeat(
        self, worker_id: str, *, processed_count: int, last_heartbeat_iso: str
    ) -> None:
        is_member = await self._redis.sismember(workers_set_key(), worker_id)
        if not is_member:
            raise UnknownWorker(f"unknown worker: {worker_id}")
        await self._redis.hset(
            worker_hash_key(worker_id),
            mapping={
                "processed_count": str(processed_count),
                "last_heartbeat": last_heartbeat_iso,
            },
        )

    async def deregister(self, worker_id: str) -> None:
        removed = await self._redis.srem(workers_set_key(), worker_id)
        if not removed:
            raise UnknownWorker(f"unknown worker: {worker_id}")
        await self._redis.delete(worker_hash_key(worker_id))

    async def list_all(self) -> list[dict[str, Any]]:
        members = await self._redis.smembers(workers_set_key())
        out: list[dict[str, Any]] = []
        for raw_member in members:
            worker_id = (
                raw_member.decode() if isinstance(raw_member, (bytes, bytearray)) else raw_member
            )
            data = _decode_hash(await self._redis.hgetall(worker_hash_key(worker_id)))
            out.append(
                {
                    "worker_id": worker_id,
                    "registered_at": data.get("registered_at"),
                    "last_heartbeat": data.get("last_heartbeat"),
                    "processed_count": int(data.get("processed_count", "0")),
                }
            )
        return out
