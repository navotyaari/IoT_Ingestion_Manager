from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

ScalingAction = Literal["SCALE_UP", "SCALE_DOWN", "NONE"]


@dataclass(frozen=True)
class ScalingDecision:
    current_throughput: float
    active_workers: int
    recommended_action: ScalingAction
    recommended_workers: int
    reason: str


class ScalingService:
    def decide(self, *, active: int, rate: float, config) -> ScalingDecision:
        workers = config.workers

        if active < workers.min:
            return ScalingDecision(rate, active, "SCALE_UP", workers.min, "below_min")

        if active > workers.max:
            return ScalingDecision(rate, active, "SCALE_DOWN", workers.max, "above_max")

        if rate <= 0:
            return ScalingDecision(rate, active, "NONE", active, "no_traffic")

        per_worker = rate / active
        if per_worker > workers.scale_up_per_worker:
            return ScalingDecision(rate, active, "SCALE_UP", active + 1, "high_throughput")

        if per_worker < workers.scale_down_per_worker:
            return ScalingDecision(rate, active, "SCALE_DOWN", active - 1, "low_throughput")

        return ScalingDecision(rate, active, "NONE", active, "within_band")
