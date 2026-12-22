from datetime import datetime, timezone

import pytest

pytestmark = pytest.mark.http


def _body(sensor_id: str = "s1") -> dict:
    return {
        "sensor_id": sensor_id,
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "readings": {"temp": 21.0},
        "metadata": {},
    }


def test_scaling_recommendation_returns_full_shape(client) -> None:
    for _ in range(3):
        client.post("/api/v1/sensors/data", json=_body())
    client.post("/api/v1/workers", json={"worker_id": "w1"})
    client.put("/api/v1/workers/w1/health", json={"processed_count": 10})

    response = client.get("/api/v1/scaling/recommendation")
    assert response.status_code == 200
    payload = response.json()

    for key in (
        "current_throughput",
        "active_workers",
        "recommended_action",
        "recommended_workers",
        "reason",
        "window_seconds",
        "registered_workers",
    ):
        assert key in payload, f"missing {key}"

    assert payload["recommended_action"] in {"SCALE_UP", "SCALE_DOWN", "NONE"}
