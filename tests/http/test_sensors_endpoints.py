from datetime import datetime, timedelta, timezone

import pytest

pytestmark = pytest.mark.http


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _body(sensor_id: str, *, offset_seconds: int = 0) -> dict:
    ts = (datetime.now(timezone.utc) - timedelta(seconds=offset_seconds)).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    return {
        "sensor_id": sensor_id,
        "timestamp": ts,
        "readings": {"temp": 21.5},
        "metadata": {"location": "lab"},
    }


def test_post_sensors_data_creates_reading_and_sensor(client) -> None:
    response = client.post("/api/v1/sensors/data", json=_body("sensor-a"))
    assert response.status_code == 201
    payload = response.json()
    assert payload["sensor_id"] == "sensor-a"
    assert payload["readings"] == {"temp": 21.5}
    assert "server_timestamp" in payload

    listing = client.get("/api/v1/sensors").json()
    assert "sensor-a" in listing


def test_list_sensors_returns_ids(client) -> None:
    client.post("/api/v1/sensors/data", json=_body("s1"))
    client.post("/api/v1/sensors/data", json=_body("s2"))

    response = client.get("/api/v1/sensors")
    assert response.status_code == 200
    assert set(response.json()) == {"s1", "s2"}


def test_latest_respects_limit(client) -> None:
    for offset in range(7):
        client.post("/api/v1/sensors/data", json=_body("s1", offset_seconds=offset))

    response = client.get("/api/v1/sensors/s1/data?limit=5")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 5


def test_latest_default_limit(client) -> None:
    client.post("/api/v1/sensors/data", json=_body("s1"))

    response = client.get("/api/v1/sensors/s1/data")
    assert response.status_code == 200
    assert len(response.json()) <= 50


def test_range_returns_readings_in_range(client) -> None:
    client.post("/api/v1/sensors/data", json=_body("s1"))

    one_hour_ago = (
        datetime.now(timezone.utc) - timedelta(hours=1)
    ).strftime("%Y-%m-%dT%H:%M:%SZ")
    in_one_hour = (
        datetime.now(timezone.utc) + timedelta(minutes=10)
    ).strftime("%Y-%m-%dT%H:%M:%SZ")

    response = client.get(
        f"/api/v1/sensors/s1/data/range?from={one_hour_ago}&to={in_one_hour}"
    )
    assert response.status_code == 200
    assert len(response.json()) >= 1
