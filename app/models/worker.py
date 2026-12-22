from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class WorkerIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    worker_id: str = Field(..., min_length=1)


class HealthIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    processed_count: int


class WorkerOut(BaseModel):
    worker_id: str
    registered_at: str
    last_heartbeat: str | None
    processed_count: int
    status: str  # "active" | "inactive"
