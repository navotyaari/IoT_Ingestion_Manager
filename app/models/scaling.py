from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class ScalingRecommendationOut(BaseModel):
    current_throughput: float
    active_workers: int
    recommended_action: Literal["SCALE_UP", "SCALE_DOWN", "NONE"]
    recommended_workers: int
    reason: str
    window_seconds: int
    registered_workers: int
