from __future__ import annotations

from datetime import datetime, timezone


def _to_ms(timestamp: datetime) -> int:
    return int(timestamp.astimezone(timezone.utc).timestamp() * 1000)


class ThroughputMeter:
    def __init__(self, *, config, repo) -> None:
        self._config = config
        self._repo = repo
        self._window_s = config.throughput.window_seconds

    async def record(self, server_ts_ms: int) -> None:
        await self._repo.record(server_ts_ms=server_ts_ms)

    async def rate(self, *, now: datetime) -> float:
        count = await self._repo.count_in_window(
            now_ms=_to_ms(now), window_s=self._window_s
        )
        return count / self._window_s

    async def sample_count(self, *, now: datetime) -> int:
        return await self._repo.count_in_window(
            now_ms=_to_ms(now), window_s=self._window_s
        )

    @property
    def window_seconds(self) -> int:
        return self._window_s
