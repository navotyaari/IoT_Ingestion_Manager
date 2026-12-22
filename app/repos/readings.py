from __future__ import annotations

import json
import uuid
from typing import Any

from app.repos.keys import sensor_readings_zset


def _decode_blobs(members: list[bytes]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for member in members:
        raw = member.decode() if isinstance(member, (bytes, bytearray)) else member
        out.append(json.loads(raw))
    return out


class ReadingsRepo:
    def __init__(self, redis) -> None:
        self._redis = redis

    async def add(
        self,
        *,
        sensor_id: str,
        timestamp_ms: int,
        server_ts_ms: int,
        readings: dict[str, Any],
        metadata: dict[str, Any],
    ) -> None:
        blob = {
            "timestamp": timestamp_ms,
            "server_timestamp": server_ts_ms,
            "readings": readings,
            "metadata": metadata,
            "_id": str(uuid.uuid4()),
        }
        await self._redis.zadd(
            sensor_readings_zset(sensor_id),
            {json.dumps(blob, separators=(",", ":"), sort_keys=True): timestamp_ms},
        )

    async def range(self, sensor_id: str, from_ms: int, to_ms: int) -> list[dict[str, Any]]:
        members = await self._redis.zrangebyscore(
            sensor_readings_zset(sensor_id), from_ms, to_ms
        )
        return _decode_blobs(members)

    async def latest(self, sensor_id: str, limit: int) -> list[dict[str, Any]]:
        if limit <= 0:
            return []
        members = await self._redis.zrevrange(
            sensor_readings_zset(sensor_id), 0, limit - 1
        )
        return _decode_blobs(members)
