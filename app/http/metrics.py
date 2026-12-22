from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from app.http.deps import get_throughput_meter
from app.models.metrics import ThroughputMetricsOut
from app.services.throughput import ThroughputMeter

router = APIRouter(prefix="/api/v1", tags=["metrics"])


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _iso_z(timestamp: datetime) -> str:
    return timestamp.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


@router.get("/metrics/throughput", response_model=ThroughputMetricsOut)
async def throughput_metrics(
    meter: ThroughputMeter = Depends(get_throughput_meter),
) -> dict:
    now = _now_utc()
    # sample_count triggers prune-on-read; rate uses the same window for consistency.
    sample_count = await meter.sample_count(now=now)
    current_rate = sample_count / meter.window_seconds
    return {
        "current_throughput": current_rate,
        "window_seconds": meter.window_seconds,
        "sample_count": sample_count,
        "measured_at": _iso_z(now),
    }
