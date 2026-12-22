from __future__ import annotations

import uuid

from app.repos.keys import throughput_zset_key


class ThroughputRepo:
    def __init__(self, redis) -> None:
        self._redis = redis

    async def record(self, *, server_ts_ms: int) -> None:
        await self._redis.zadd(throughput_zset_key(), {str(uuid.uuid4()): server_ts_ms})

    async def count_in_window(self, *, now_ms: int, window_s: int) -> int:
        cutoff_ms = now_ms - window_s * 1000
        # Prune-on-read: everything strictly older than the window is dropped
        # before we count, so the ZSET never grows unbounded on read-paths.
        await self._redis.zremrangebyscore(throughput_zset_key(), 0, cutoff_ms - 1)
        return int(await self._redis.zcount(throughput_zset_key(), cutoff_ms, "+inf"))
