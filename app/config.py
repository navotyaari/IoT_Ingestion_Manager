import tomllib
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class RedisConfig:
    url: str
    db: int


@dataclass(frozen=True)
class AppConfig:
    host: str
    port: int
    log_level: str


@dataclass(frozen=True)
class HttpConfig:
    max_body_kb: int


@dataclass(frozen=True)
class ThroughputConfig:
    window_seconds: int


@dataclass(frozen=True)
class WorkersConfig:
    staleness_seconds: int
    min: int
    max: int
    scale_up_per_worker: int
    scale_down_per_worker: int


@dataclass(frozen=True)
class ReadingsConfig:
    default_limit: int
    max_limit: int
    max_window_hours: int


@dataclass(frozen=True)
class TimestampsConfig:
    skew_future_minutes: int
    skew_past_hours: int


@dataclass(frozen=True)
class Config:
    redis: RedisConfig
    app: AppConfig
    http: HttpConfig
    throughput: ThroughputConfig
    workers: WorkersConfig
    readings: ReadingsConfig
    timestamps: TimestampsConfig


_SECTIONS: dict[str, type] = {
    "redis": RedisConfig,
    "app": AppConfig,
    "http": HttpConfig,
    "throughput": ThroughputConfig,
    "workers": WorkersConfig,
    "readings": ReadingsConfig,
    "timestamps": TimestampsConfig,
}


def _build_section(name: str, raw: dict[str, Any], cls: type) -> Any:
    expected = {f.name for f in fields(cls)}
    missing = expected - raw.keys()
    if missing:
        key = sorted(missing)[0]
        raise ConfigError(f"missing key '{key}' in section [{name}]")
    extra = raw.keys() - expected
    payload = {k: raw[k] for k in expected}
    if extra:
        # Unknown keys are not fatal; ignore to stay forward-compatible,
        # but prefer strict for a take-home: raise to surface typos.
        raise ConfigError(
            f"unknown key(s) {sorted(extra)} in section [{name}]"
        )
    return cls(**payload)


def load_config(path: str | Path) -> Config:
    path = Path(path)
    if not path.exists():
        raise ConfigError(f"config file not found: {path}")
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"invalid TOML in {path}: {exc}") from exc

    built: dict[str, Any] = {}
    for section, cls in _SECTIONS.items():
        if section not in raw:
            raise ConfigError(f"missing section [{section}] in {path}")
        if not isinstance(raw[section], dict):
            raise ConfigError(f"section [{section}] must be a table")
        built[section] = _build_section(section, raw[section], cls)

    return Config(**built)
