import pytest

from app.repos import keys

pytestmark = pytest.mark.unit


def test_sensors_set_key() -> None:
    assert keys.sensors_set_key() == "sensors"


def test_sensor_readings_zset() -> None:
    assert keys.sensor_readings_zset("s1") == "sensor:s1:readings"


def test_workers_set_key() -> None:
    assert keys.workers_set_key() == "workers"


def test_worker_hash_key() -> None:
    assert keys.worker_hash_key("w1") == "worker:w1"


def test_throughput_zset_key() -> None:
    assert keys.throughput_zset_key() == "throughput"
