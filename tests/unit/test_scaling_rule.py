from dataclasses import dataclass

import pytest

from app.services.scaling import ScalingService, ScalingDecision

pytestmark = pytest.mark.unit


@dataclass(frozen=True)
class _WorkersCfg:
    min: int = 2
    max: int = 10
    scale_up_per_worker: int = 1500
    scale_down_per_worker: int = 1000
    staleness_seconds: int = 30


@dataclass(frozen=True)
class _Cfg:
    workers: _WorkersCfg


@pytest.fixture
def config() -> _Cfg:
    return _Cfg(workers=_WorkersCfg())


def _decide(active: int, rate: float, config: _Cfg) -> ScalingDecision:
    return ScalingService().decide(active=active, rate=rate, config=config)


def test_below_min(config) -> None:
    decision = _decide(active=0, rate=0, config=config)
    assert decision.recommended_action == "SCALE_UP"
    assert decision.recommended_workers == 2
    assert decision.reason == "below_min"


def test_above_max(config) -> None:
    decision = _decide(active=12, rate=500, config=config)
    assert decision.recommended_action == "SCALE_DOWN"
    assert decision.recommended_workers == 10
    assert decision.reason == "above_max"


def test_no_traffic_short_circuits(config) -> None:
    decision = _decide(active=5, rate=0, config=config)
    assert decision.recommended_action == "NONE"
    assert decision.reason == "no_traffic"
    assert decision.recommended_workers == 5


def test_high_throughput(config) -> None:
    decision = _decide(active=5, rate=9000, config=config)
    assert decision.recommended_action == "SCALE_UP"
    assert decision.reason == "high_throughput"


def test_low_throughput(config) -> None:
    decision = _decide(active=5, rate=3000, config=config)
    assert decision.recommended_action == "SCALE_DOWN"
    assert decision.reason == "low_throughput"


def test_within_band(config) -> None:
    decision = _decide(active=5, rate=6000, config=config)
    assert decision.recommended_action == "NONE"
    assert decision.reason == "within_band"
    assert decision.recommended_workers == 5


def test_boundary_upper_strict_greater_than(config) -> None:
    # 2 workers at exactly 1500 msg/s each → not > 1500.
    decision = _decide(active=2, rate=3000, config=config)
    assert decision.recommended_action == "NONE"
    assert decision.reason == "within_band"


def test_boundary_lower_strict_less_than(config) -> None:
    # 2 workers at exactly 1000 msg/s each → not < 1000.
    decision = _decide(active=2, rate=2000, config=config)
    assert decision.recommended_action == "NONE"
    assert decision.reason == "within_band"
