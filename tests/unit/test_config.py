from pathlib import Path

import pytest

from app.config import ConfigError, load_config

pytestmark = pytest.mark.unit


_VALID_TOML = """
[redis]
url = "redis://localhost:6379"
db = 0

[app]
host = "127.0.0.1"
port = 8000
log_level = "INFO"

[http]
max_body_kb = 8

[throughput]
window_seconds = 60

[workers]
staleness_seconds = 30
min = 1
max = 10
scale_up_per_worker = 1500
scale_down_per_worker = 1000

[readings]
default_limit = 50
max_limit = 500
max_window_hours = 24

[timestamps]
skew_future_minutes = 5
skew_past_hours = 24
"""


def _write(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "config.toml"
    path.write_text(body, encoding="utf-8")
    return path


def test_load_config_valid(tmp_path: Path) -> None:
    config = load_config(_write(tmp_path, _VALID_TOML))

    assert config.redis.url == "redis://localhost:6379"
    assert config.redis.db == 0
    assert config.app.host == "127.0.0.1"
    assert config.app.port == 8000
    assert config.app.log_level == "INFO"
    assert config.http.max_body_kb == 8
    assert config.throughput.window_seconds == 60
    assert config.workers.staleness_seconds == 30
    assert config.workers.min == 1
    assert config.workers.max == 10
    assert config.workers.scale_up_per_worker == 1500
    assert config.workers.scale_down_per_worker == 1000
    assert config.readings.default_limit == 50
    assert config.readings.max_limit == 500
    assert config.readings.max_window_hours == 24
    assert config.timestamps.skew_future_minutes == 5
    assert config.timestamps.skew_past_hours == 24


def test_load_config_missing_section_names_the_section(tmp_path: Path) -> None:
    body = _VALID_TOML.replace("[throughput]\nwindow_seconds = 60\n", "")
    with pytest.raises(ConfigError, match="throughput"):
        load_config(_write(tmp_path, body))


def test_load_config_missing_key_names_the_key(tmp_path: Path) -> None:
    body = _VALID_TOML.replace("scale_up_per_worker = 1500\n", "")
    with pytest.raises(ConfigError, match="scale_up_per_worker"):
        load_config(_write(tmp_path, body))


def test_load_config_nonexistent_path_raises(tmp_path: Path) -> None:
    missing = tmp_path / "does_not_exist.toml"
    with pytest.raises(ConfigError, match="does_not_exist"):
        load_config(missing)
