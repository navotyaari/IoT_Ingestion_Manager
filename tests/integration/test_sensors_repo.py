import pytest

from app.repos.sensors import SensorsRepo

pytestmark = pytest.mark.integration


async def test_add_if_absent_is_idempotent(redis_client) -> None:
    repo = SensorsRepo(redis_client)

    await repo.add_if_absent("sensor-a")
    await repo.add_if_absent("sensor-a")

    members = await redis_client.smembers("sensors")
    assert members == {b"sensor-a"}


async def test_list_all_returns_registered_sensor_ids(redis_client) -> None:
    repo = SensorsRepo(redis_client)

    await repo.add_if_absent("s1")
    await repo.add_if_absent("s2")

    assert set(await repo.list_all()) == {"s1", "s2"}


async def test_exists_reflects_registration(redis_client) -> None:
    repo = SensorsRepo(redis_client)

    assert await repo.exists("s1") is False
    await repo.add_if_absent("s1")
    assert await repo.exists("s1") is True
