from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ReadingIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sensor_id: str = Field(..., min_length=1)
    timestamp: str = Field(..., min_length=1)
    readings: dict[str, Any]
    metadata: dict[str, Any] = Field(default_factory=dict)


class ReadingOut(BaseModel):
    sensor_id: str
    timestamp: str
    readings: dict[str, Any]
    metadata: dict[str, Any]
    server_timestamp: str
