from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Response, status

from app.http.deps import get_worker_service
from app.models.worker import HealthIn, WorkerIn, WorkerOut
from app.services.workers import WorkerService

router = APIRouter(prefix="/api/v1", tags=["workers"])


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


@router.post("/workers", status_code=status.HTTP_201_CREATED, response_model=WorkerOut)
async def register_worker(
    payload: WorkerIn,
    service: WorkerService = Depends(get_worker_service),
) -> dict[str, Any]:
    now = _now_utc()
    await service.register(payload.worker_id, now=now)
    records = await service.list_all(now=now)
    record = next(r for r in records if r["worker_id"] == payload.worker_id)
    return record


@router.put("/workers/{worker_id}/health", response_model=WorkerOut)
async def heartbeat_worker(
    worker_id: str,
    payload: HealthIn,
    service: WorkerService = Depends(get_worker_service),
) -> dict[str, Any]:
    now = _now_utc()
    await service.heartbeat(worker_id, processed_count=payload.processed_count, now=now)
    records = await service.list_all(now=now)
    record = next(r for r in records if r["worker_id"] == worker_id)
    return record


@router.get("/workers")
async def list_workers(
    service: WorkerService = Depends(get_worker_service),
) -> list[dict[str, Any]]:
    return await service.list_all(now=_now_utc())


@router.delete("/workers/{worker_id}", status_code=status.HTTP_204_NO_CONTENT)
async def deregister_worker(
    worker_id: str,
    service: WorkerService = Depends(get_worker_service),
) -> Response:
    await service.deregister(worker_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
