from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.__main__ import create_app
from app.config import load_config

pytestmark = pytest.mark.http


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _valid_body(sensor_id: str = "s1") -> dict:
    return {
        "sensor_id": sensor_id,
        "timestamp": _now_iso(),
        "readings": {"temp": 21.0},
        "metadata": {},
    }


def _assert_error_shape(payload: dict, *, code: str) -> None:
    assert set(payload) == {"error", "message", "details"}
    assert payload["error"] == code


def test_missing_timestamp_returns_400_invalid_body(client) -> None:
    body = _valid_body()
    del body["timestamp"]
    response = client.post("/api/v1/sensors/data", json=body)
    assert response.status_code == 400
    _assert_error_shape(response.json(), code="invalid_body")


def test_naive_timestamp_returns_400_invalid_timestamp(client) -> None:
    body = _valid_body()
    body["timestamp"] = "2026-12-22T11:34:17"
    response = client.post("/api/v1/sensors/data", json=body)
    assert response.status_code == 400
    _assert_error_shape(response.json(), code="invalid_timestamp")


def test_future_skew_returns_400_timestamp_skew(client) -> None:
    body = _valid_body()
    body["timestamp"] = (
        datetime.now(timezone.utc) + timedelta(minutes=10)
    ).strftime("%Y-%m-%dT%H:%M:%SZ")
    response = client.post("/api/v1/sensors/data", json=body)
    assert response.status_code == 400
    _assert_error_shape(response.json(), code="timestamp_skew")


def test_body_too_large_returns_413_payload_too_large(client) -> None:
    body = _valid_body()
    body["metadata"] = {"blob": "x" * 9000}
    response = client.post("/api/v1/sensors/data", json=body)
    assert response.status_code == 413
    _assert_error_shape(response.json(), code="payload_too_large")


def test_range_from_after_to_returns_400_invalid_range(client) -> None:
    client.post("/api/v1/sensors/data", json=_valid_body("s1"))
    from_ts = (datetime.now(timezone.utc) + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    to_ts = (datetime.now(timezone.utc) - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")

    response = client.get(f"/api/v1/sensors/s1/data/range?from={from_ts}&to={to_ts}")
    assert response.status_code == 400
    _assert_error_shape(response.json(), code="invalid_range")


def test_range_window_too_wide_returns_400_invalid_range(client) -> None:
    client.post("/api/v1/sensors/data", json=_valid_body("s1"))
    from_ts = (datetime.now(timezone.utc) - timedelta(hours=48)).strftime("%Y-%m-%dT%H:%M:%SZ")
    to_ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    response = client.get(f"/api/v1/sensors/s1/data/range?from={from_ts}&to={to_ts}")
    assert response.status_code == 400
    _assert_error_shape(response.json(), code="invalid_range")


def test_limit_zero_returns_400_limit_out_of_range(client) -> None:
    client.post("/api/v1/sensors/data", json=_valid_body("s1"))
    response = client.get("/api/v1/sensors/s1/data?limit=0")
    assert response.status_code == 400
    _assert_error_shape(response.json(), code="limit_out_of_range")


def test_limit_too_large_returns_400_limit_out_of_range(client) -> None:
    client.post("/api/v1/sensors/data", json=_valid_body("s1"))
    response = client.get("/api/v1/sensors/s1/data?limit=9999")
    assert response.status_code == 400
    _assert_error_shape(response.json(), code="limit_out_of_range")


def test_limit_non_integer_returns_400_invalid_body(client) -> None:
    client.post("/api/v1/sensors/data", json=_valid_body("s1"))
    response = client.get("/api/v1/sensors/s1/data?limit=foo")
    assert response.status_code == 400
    _assert_error_shape(response.json(), code="invalid_body")


def test_unknown_sensor_returns_404_sensor_not_found(client) -> None:
    response = client.get("/api/v1/sensors/ghost/data")
    assert response.status_code == 404
    _assert_error_shape(response.json(), code="sensor_not_found")


def test_heartbeat_unknown_worker_returns_404(client) -> None:
    response = client.put("/api/v1/workers/ghost/health", json={"processed_count": 1})
    assert response.status_code == 404
    _assert_error_shape(response.json(), code="worker_not_found")


def test_delete_unknown_worker_returns_404(client) -> None:
    response = client.delete("/api/v1/workers/ghost")
    assert response.status_code == 404
    _assert_error_shape(response.json(), code="worker_not_found")


def test_heartbeat_negative_processed_count_returns_400(client) -> None:
    client.post("/api/v1/workers", json={"worker_id": "w1"})
    response = client.put(
        "/api/v1/workers/w1/health", json={"processed_count": -1}
    )
    assert response.status_code == 400
    _assert_error_shape(response.json(), code="invalid_payload")


def test_redis_down_returns_503_redis_unavailable() -> None:
    down_config = load_config(
        Path(__file__).parent.parent.parent / "config" / "test_redis_down.toml"
    )
    app = create_app(down_config)
    with TestClient(app) as isolated_client:
        response = isolated_client.get("/api/v1/scaling/recommendation")
    assert response.status_code == 503
    _assert_error_shape(response.json(), code="redis_unavailable")
