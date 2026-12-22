# IoT Data Ingestion & Microservice Manager

## Overview

A small asynchronous FastAPI service that ingests sensor readings, tracks a fleet of worker processes, measures short-window throughput, and recommends scaling decisions. All state is kept in Redis. Configuration is TOML-only and selected explicitly at startup.

## Quick start

```
docker compose up
```

Then verify the service is up:

```
curl http://localhost:8000/health
```

## Running tests

```
pytest                 # full suite (needs Redis on localhost:6379)
pytest -m unit         # offline, scaling rule + timestamp policy
pytest -m "not http"   # unit + integration
```

## Endpoints

| Method | Path                                           | Purpose                                         |
| ------ | ---------------------------------------------- | ----------------------------------------------- |
| POST   | /api/v1/sensors/data                           | Ingest one reading                              |
| GET    | /api/v1/sensors                                | List known sensor ids                           |
| GET    | /api/v1/sensors/{sensor_id}/data               | Most recent readings for a sensor               |
| GET    | /api/v1/sensors/{sensor_id}/data/range         | Readings for a sensor in a time range           |
| POST   | /api/v1/workers                                | Register a worker                               |
| GET    | /api/v1/workers                                | List all workers                                |
| DELETE | /api/v1/workers/{worker_id}                    | Deregister a worker                             |
| PUT    | /api/v1/workers/{worker_id}/health             | Submit a heartbeat with processed_count         |
| GET    | /api/v1/scaling/recommendation                 | Scaling decision for the current window         |
| GET    | /api/v1/metrics/throughput                     | Rate and sample count over the current window   |
| GET    | /health                                        | Liveness probe                                  |

## Configuration

All configuration lives in TOML files under `config/`. Three files are provided: `default.toml` (local run), `docker.toml` (container), `test.toml` (test suite on Redis db 1). The entrypoint selects one with `python -m app --config <path>`.

| Key                                   | Default  | Meaning                                                       |
| ------------------------------------- | -------- | ------------------------------------------------------------- |
| redis.url                             | (varies) | Redis connection URL                                          |
| redis.db                              | 0        | Redis logical database number                                 |
| app.host                              | 127.0.0.1| Bind host                                                     |
| app.port                              | 8000     | Bind port                                                     |
| app.log_level                         | INFO     | Uvicorn log level                                             |
| http.max_body_kb                      | 8        | Max request body size, in KB; larger returns 413              |
| throughput.window_seconds             | 60       | Sliding window used for rate and scaling                      |
| workers.staleness_seconds             | 30       | A worker is "active" only if heartbeated within this window   |
| workers.min                           | 1        | Lower bound used by the scaling rule                          |
| workers.max                           | 10       | Upper bound used by the scaling rule                          |
| workers.scale_up_per_worker           | 1500     | Per-worker rate above which scale-up is suggested             |
| workers.scale_down_per_worker         | 1000     | Per-worker rate below which scale-down is suggested           |
| readings.default_limit                | 50       | Default `limit` for the latest-readings endpoint              |
| readings.max_limit                    | 500      | Hard cap on `limit`                                           |
| readings.max_window_hours             | 24       | Max span of a `range` query                                   |
| timestamps.skew_future_minutes        | 5        | Reject client timestamps more than N minutes in the future    |
| timestamps.skew_past_hours            | 24       | Reject client timestamps more than N hours in the past        |

## Design decisions

- All runtime configuration is sourced from TOML files and selected with `--config`; no environment variables anywhere.
- Hybrid timestamp policy: the client-provided timestamp is the storage/query key, while throughput is measured against the server clock.
- The scaling rule is a pure function. It has no I/O and is covered by unit tests without Redis.

## With more time

- `ZREMRANGEBYRANK` trim per sensor to bound reading retention.
- Probabilistic prune on the throughput write path (reduces unbounded growth between reads).
- Authentication and multi-tenancy (per-tenant key namespacing).
- Redis persistence (AOF/RDB) enabled, plus a secrets layer for connection credentials.
- Pagination on list endpoints.
- Prometheus / OpenTelemetry metrics emission.
- CI configuration with linting and pre-commit hooks.
- Load / latency verification harness.
- Worker TTL for automatic stale-worker cleanup.
- Richer sensor metadata responses (currently IDs-only).
