import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.errors import (
    InvalidPayload,
    InvalidTimestamp,
    RedisUnavailable,
    SkewOutOfBounds,
    UnknownSensor,
    UnknownWorker,
    register_error_handlers,
)

pytestmark = pytest.mark.unit


def _build_test_app() -> FastAPI:
    app = FastAPI()
    register_error_handlers(app)

    @app.get("/raise/unknown-worker")
    def _unknown_worker() -> None:
        raise UnknownWorker("worker 'w1' is not registered")

    @app.get("/raise/unknown-sensor")
    def _unknown_sensor() -> None:
        raise UnknownSensor("sensor 's1' is not registered")

    @app.get("/raise/invalid-timestamp")
    def _invalid_ts() -> None:
        raise InvalidTimestamp("must be ISO-8601 UTC")

    @app.get("/raise/skew")
    def _skew() -> None:
        raise SkewOutOfBounds("too far in the future")

    @app.get("/raise/invalid-payload")
    def _bad_payload() -> None:
        raise InvalidPayload(
            "limit must be between 1 and 500",
            code="limit_out_of_range",
            details={"limit": 9999},
        )

    @app.get("/raise/redis-down")
    def _redis_down() -> None:
        raise RedisUnavailable("cannot reach redis")

    class Body(BaseModel):
        name: str
        age: int

    @app.post("/validate")
    def _validate(body: Body) -> dict:
        return {"ok": True}

    return app


@pytest.fixture
def client() -> TestClient:
    return TestClient(_build_test_app())


def _assert_error_shape(payload: dict, code: str) -> None:
    assert payload["error"] == code
    assert isinstance(payload["message"], str) and payload["message"]
    assert isinstance(payload.get("details"), dict)


def test_unknown_worker_returns_404(client: TestClient) -> None:
    response = client.get("/raise/unknown-worker")
    assert response.status_code == 404
    _assert_error_shape(response.json(), "worker_not_found")


def test_unknown_sensor_returns_404(client: TestClient) -> None:
    response = client.get("/raise/unknown-sensor")
    assert response.status_code == 404
    _assert_error_shape(response.json(), "sensor_not_found")


def test_invalid_timestamp_returns_400(client: TestClient) -> None:
    response = client.get("/raise/invalid-timestamp")
    assert response.status_code == 400
    _assert_error_shape(response.json(), "invalid_timestamp")


def test_skew_returns_400(client: TestClient) -> None:
    response = client.get("/raise/skew")
    assert response.status_code == 400
    _assert_error_shape(response.json(), "timestamp_skew")


def test_invalid_payload_can_override_code(client: TestClient) -> None:
    response = client.get("/raise/invalid-payload")
    assert response.status_code == 400
    body = response.json()
    _assert_error_shape(body, "limit_out_of_range")
    assert body["details"] == {"limit": 9999}


def test_redis_unavailable_returns_503(client: TestClient) -> None:
    response = client.get("/raise/redis-down")
    assert response.status_code == 503
    _assert_error_shape(response.json(), "redis_unavailable")


def test_request_validation_error_remaps_to_400(client: TestClient) -> None:
    response = client.post("/validate", json={"name": "ok"})  # missing `age`
    assert response.status_code == 400
    body = response.json()
    _assert_error_shape(body, "invalid_body")
    # details should mention the missing field path
    assert "age" in str(body["details"]).lower()
