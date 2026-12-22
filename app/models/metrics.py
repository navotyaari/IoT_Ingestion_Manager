from __future__ import annotations

from pydantic import BaseModel


class ThroughputMetricsOut(BaseModel):
    current_throughput: float
    window_seconds: int
    sample_count: int
    measured_at: str
