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


def test_metrics_endpoint_returns_full_shape(client) -> None:
    for _ in range(5):
        client.post("/api/v1/sensors/data", json=_body())

    response = client.get("/api/v1/metrics/throughput")
    assert response.status_code == 200
    payload = response.json()
    assert set(payload) == {"current_throughput", "window_seconds", "sample_count", "measured_at"}
    assert payload["sample_count"] >= 5
    assert payload["window_seconds"] == 60
