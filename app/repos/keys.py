def sensors_set_key() -> str:
    return "sensors"


def sensor_readings_zset(sensor_id: str) -> str:
    return f"sensor:{sensor_id}:readings"


def workers_set_key() -> str:
    return "workers"


def worker_hash_key(worker_id: str) -> str:
    return f"worker:{worker_id}"


def throughput_zset_key() -> str:
    return "throughput"
