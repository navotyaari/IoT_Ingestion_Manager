import pytest

pytestmark = pytest.mark.http


def test_register_worker_returns_201(client) -> None:
    response = client.post("/api/v1/workers", json={"worker_id": "w1"})
    assert response.status_code == 201


def test_heartbeat_marks_worker_active(client) -> None:
    client.post("/api/v1/workers", json={"worker_id": "w1"})

    response = client.put(
        "/api/v1/workers/w1/health", json={"processed_count": 42}
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["worker_id"] == "w1"
    assert payload["processed_count"] == 42
    assert payload["status"] == "active"


def test_list_workers_contains_registered(client) -> None:
    client.post("/api/v1/workers", json={"worker_id": "w1"})
    client.put("/api/v1/workers/w1/health", json={"processed_count": 7})

    response = client.get("/api/v1/workers")
    assert response.status_code == 200
    ids = {record["worker_id"]: record for record in response.json()}
    assert "w1" in ids
    assert ids["w1"]["status"] == "active"


def test_deregister_worker_returns_204(client) -> None:
    client.post("/api/v1/workers", json={"worker_id": "w1"})

    response = client.delete("/api/v1/workers/w1")
    assert response.status_code == 204
