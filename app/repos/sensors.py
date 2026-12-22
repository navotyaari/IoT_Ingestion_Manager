from __future__ import annotations

from app.repos.keys import sensors_set_key


class SensorsRepo:
    def __init__(self, redis) -> None:
        self._redis = redis

    async def add_if_absent(self, sensor_id: str) -> None:
        await self._redis.sadd(sensors_set_key(), sensor_id)

    async def list_all(self) -> list[str]:
        members = await self._redis.smembers(sensors_set_key())
        return [m.decode() if isinstance(m, (bytes, bytearray)) else m for m in members]

    async def exists(self, sensor_id: str) -> bool:
        return bool(await self._redis.sismember(sensors_set_key(), sensor_id))
