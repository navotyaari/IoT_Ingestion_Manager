from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from app.config import Config
from app.http.deps import (
    get_config,
    get_scaling_service,
    get_throughput_meter,
    get_worker_service,
)
from app.models.scaling import ScalingRecommendationOut
from app.services.scaling import ScalingService
from app.services.throughput import ThroughputMeter
from app.services.workers import WorkerService

router = APIRouter(prefix="/api/v1", tags=["scaling"])


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


@router.get("/scaling/recommendation", response_model=ScalingRecommendationOut)
async def recommendation(
    config: Config = Depends(get_config),
    worker_service: WorkerService = Depends(get_worker_service),
    throughput_meter: ThroughputMeter = Depends(get_throughput_meter),
    scaling_service: ScalingService = Depends(get_scaling_service),
) -> dict:
    now = _now_utc()
    active = await worker_service.count_active(now=now)
    rate = await throughput_meter.rate(now=now)
    registered = await worker_service.count_registered()

    decision = scaling_service.decide(active=active, rate=rate, config=config)
    return {
        "current_throughput": decision.current_throughput,
        "active_workers": decision.active_workers,
        "recommended_action": decision.recommended_action,
        "recommended_workers": decision.recommended_workers,
        "reason": decision.reason,
        "window_seconds": config.throughput.window_seconds,
        "registered_workers": registered,
    }
