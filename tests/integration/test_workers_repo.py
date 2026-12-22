import pytest

from app.errors import UnknownWorker
from app.repos.workers import WorkersRepo

pytestmark = pytest.mark.integration


async def test_register_sets_fields_and_defaults(redis_client) -> None:
    repo = WorkersRepo(redis_client)

    await repo.register("w1", registered_at_iso="2026-12-22T11:00:00+00:00")

    assert await redis_client.sismember("workers", "w1")
    hash_data = await redis_client.hgetall("worker:w1")
    decoded = {k.decode(): v.decode() for k, v in hash_data.items()}
    assert decoded["registered_at"] == "2026-12-22T11:00:00+00:00"
    assert decoded["processed_count"] == "0"
    assert "last_heartbeat" not in decoded


async def test_heartbeat_updates_fields(redis_client) -> None:
    repo = WorkersRepo(redis_client)
    await repo.register("w1", registered_at_iso="2026-12-22T11:00:00+00:00")

    await repo.heartbeat(
        "w1", processed_count=42, last_heartbeat_iso="2026-12-22T11:01:00+00:00"
    )

    hash_data = await redis_client.hgetall("worker:w1")
    decoded = {k.decode(): v.decode() for k, v in hash_data.items()}
    assert decoded["processed_count"] == "42"
    assert decoded["last_heartbeat"] == "2026-12-22T11:01:00+00:00"


async def test_heartbeat_unknown_worker_raises(redis_client) -> None:
    repo = WorkersRepo(redis_client)

    with pytest.raises(UnknownWorker):
        await repo.heartbeat(
            "ghost", processed_count=1, last_heartbeat_iso="2026-12-22T11:01:00+00:00"
        )


async def test_deregister_removes_set_and_hash(redis_client) -> None:
    repo = WorkersRepo(redis_client)
    await repo.register("w1", registered_at_iso="2026-12-22T11:00:00+00:00")

    await repo.deregister("w1")

    assert await redis_client.sismember("workers", "w1") == 0
    assert await redis_client.exists("worker:w1") == 0


async def test_deregister_unknown_worker_raises(redis_client) -> None:
    repo = WorkersRepo(redis_client)

    with pytest.raises(UnknownWorker):
        await repo.deregister("ghost")


async def test_register_is_idempotent_and_preserves_state(redis_client) -> None:
    # A second register with an existing worker_id must not reset the record.
    # registered_at stays at its original value; processed_count and last_heartbeat survive.
    repo = WorkersRepo(redis_client)
    await repo.register("w1", registered_at_iso="2026-12-22T11:00:00+00:00")
    await repo.heartbeat(
        "w1", processed_count=99, last_heartbeat_iso="2026-12-22T11:05:00+00:00"
    )

    await repo.register("w1", registered_at_iso="2026-12-22T11:10:00+00:00")

    hash_data = await redis_client.hgetall("worker:w1")
    decoded = {k.decode(): v.decode() for k, v in hash_data.items()}
    assert decoded["registered_at"] == "2026-12-22T11:00:00+00:00"
    assert decoded["processed_count"] == "99"
    assert decoded["last_heartbeat"] == "2026-12-22T11:05:00+00:00"


async def test_list_all_returns_records(redis_client) -> None:
    repo = WorkersRepo(redis_client)

    await repo.register("w1", registered_at_iso="2026-12-22T11:00:00+00:00")
    await repo.register("w2", registered_at_iso="2026-12-22T11:00:05+00:00")
    await repo.heartbeat(
        "w1", processed_count=10, last_heartbeat_iso="2026-12-22T11:01:00+00:00"
    )

    records = await repo.list_all()
    by_id = {r["worker_id"]: r for r in records}
    assert set(by_id) == {"w1", "w2"}
    assert by_id["w1"]["processed_count"] == 10
    assert by_id["w1"]["last_heartbeat"] == "2026-12-22T11:01:00+00:00"
    assert by_id["w2"]["processed_count"] == 0
    assert by_id["w2"]["last_heartbeat"] is None
