# Architecture

## High-level shape

A single-process async HTTP service in front of one Redis instance. Three HTTP surface areas (sensor data, workers, scaling/metrics) share one layered backbone.

```
                      HTTP (FastAPI, async)
                   ┌───────────────────────────┐
  Client ──POST──▶ │  Routers / Pydantic I/O   │ ──── errors ──▶ Client
                   ├───────────────────────────┤
                   │  Services (business rules)│
                   ├───────────────────────────┤
                   │  Repositories (Redis I/O) │
                   └──────────────┬────────────┘
                                  ▼
                              ┌────────┐
                              │ Redis  │
                              └────────┘
   ─── Config layer (TOML) injected into services/repos at startup ───
```

No queues, no background workers, no secondary store. Everything is request-scoped except the Redis client and the config object, which are created once at startup and injected.

## Components

| Component | Responsibility |
| --- | --- |
| **Routers** (`app/http/`) | HTTP translation only: parse Pydantic models, call service, map exceptions to status codes. One router per concern: `sensors.py`, `workers.py`, `scaling.py`, `metrics.py`, `health.py`. |
| **Services** (`app/services/`) | Business rules. `IngestionService` (sensor auto-register, hybrid timestamp policy, skew clamp), `WorkerService` (register/deregister/heartbeat, active-worker filter, `processed_count` updates), `ScalingService` (the six-case rule), `ThroughputMeter` (record-on-ingest + window read + prune-on-read). `ScalingService.decide` is pure. |
| **Repositories** (`app/repos/`) | Redis I/O. `ReadingsRepo`, `SensorsRepo`, `WorkersRepo`, `ThroughputRepo`. `app/repos/keys.py` is the only place that builds Redis key strings. |
| **Config** (`app/config.py`) | Load TOML from `--config PATH`, validate with a dataclass schema, pass to services at startup. Fails fast on missing fields. Includes `redis.db` per environment (0 for dev/docker, 1 for tests). |
| **Entrypoint** (`app/__main__.py`) | Parse `--config`, build the app (services + repos + Redis client), hand off to uvicorn. |
| **Errors** (`app/errors.py`) | Typed domain exceptions and FastAPI exception handlers that render the standard error shape. Includes an explicit handler for `RequestValidationError` that remaps 422 to 400 so the HTTP contract is consistent. |

Routers depend on services; services depend on repos; repos depend on Redis. No upward or sideways dependencies. The scaling rule is therefore testable without HTTP or Redis in the loop.

## Data flow

**Ingest** (`POST /api/v1/sensors/data`):

1. Router validates payload (Pydantic). Malformed body returns 400 via the `RequestValidationError` remap; body larger than `max_body_kb` returns 413.
2. `IngestionService` parses the client `timestamp`, enforces the skew clamp (reject outside −24 h / +5 min) and auto-registers the sensor.
3. `ReadingsRepo.add` performs one `ZADD`. The ZSET member is a JSON blob including `server_timestamp` and a UUID `_id`, so two posts with identical `(timestamp, readings, metadata)` both persist.
4. `ThroughputRepo.record` performs one `ZADD`. No prune on the write path.
5. 201 Created, response echoes the stored reading plus the server-assigned `server_timestamp`.

**Query**:

- `GET /api/v1/sensors` reads `SMEMBERS sensors`.
- `GET /api/v1/sensors/{id}/data?limit=N` checks sensor membership (404 if missing), then `ZREVRANGE sensor:{id}:readings 0 N-1`. `N` is clamped to `[1, max_limit]` with a default from config.
- `GET /api/v1/sensors/{id}/data/range?from=&to=` validates ISO-8601 UTC on both, rejects `from > to` or a window wider than `max_window_hours` (400), checks sensor membership (404), then `ZRANGEBYSCORE`.

**Worker**:

- `POST /api/v1/workers` → `SADD` + `HSET registered_at`.
- `PUT /api/v1/workers/{id}/health` → service validates `processed_count >= 0`, then `HSET last_heartbeat, processed_count`. Unknown worker returns 404.
- `GET /api/v1/workers` returns each record with a derived `status` ("active" if `(now − last_heartbeat) ≤ staleness`, else "inactive").
- `DELETE /api/v1/workers/{id}` → `SREM` + `DEL hash`, 204. Unknown worker returns 404.

**Scaling** (`GET /api/v1/scaling/recommendation`):

1. `WorkerService.count_active(now)` filters by staleness window.
2. `ThroughputMeter.rate(now)` prunes entries older than `now − window` (`ZREMRANGEBYSCORE`) and returns `ZCOUNT / window_seconds`.
3. `ScalingService.decide(active, rate, config)` applies the six ordered rules.
4. Response carries `current_throughput`, `active_workers`, `recommended_action`, `recommended_workers`, `reason`, plus `window_seconds` and `registered_workers` as debug extras.

**Metrics** (`GET /api/v1/metrics/throughput`): same pruned read as scaling; response adds `sample_count` and `measured_at`.

## Concurrency

- FastAPI + uvicorn, single worker process, single event loop. No horizontal scaling.
- Redis commands are atomic; no `MULTI/EXEC` in v1.
- Duplicate `(timestamp, readings, metadata)` posts both persist because the ZSET member embeds a UUID.
- Register-twice-concurrently is idempotent (`SADD` + `HSET`).
- Active-worker counting is a point-in-time read; a worker going stale mid-request is accepted noise.

## Performance notes

- Ingestion ceiling 5K msg/s; request latency band ≤100 req/s.
- Hot path (POST reading) is 3 Redis commands — roughly 3 RTTs over loopback.
- Throughput prune is lazy on read, triggered by `ThroughputMeter.rate`. Each `/scaling/recommendation` and `/metrics/throughput` call issues one `ZREMRANGEBYSCORE` before `ZCOUNT`.
- Reading ZSETs are not bounded in v1. Memory grows linearly; container restart clears it.

---

# Data model

## Entities

### Sensor

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `sensor_id` | string | yes | Caller-supplied; auto-registered on first reading POST. |

No metadata in v1. The entity exists only as membership in a Redis `SET`.

**Example:** `"sensor-greenhouse-01"`

### Reading

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `sensor_id` | string | yes | Must be present in body. |
| `timestamp` | ISO-8601 UTC | yes | Client-supplied. Used as ZSET score (ms epoch). Subject to skew clamp. |
| `readings` | JSON object | yes | Free-form measurements. |
| `metadata` | JSON object | yes | Free-form sensor info. |
| `server_timestamp` | ISO-8601 UTC | server-set, response only | Set at ingest; included in response for traceability. |

Internal only: `_id` — UUIDv4 inside the ZSET member to guarantee uniqueness even for identical `(timestamp, readings, metadata)` tuples.

**Example (request)**:

```
{
  "sensor_id": "sensor-greenhouse-01",
  "timestamp": "2026-12-22T11:34:17.001Z",
  "readings":  { "temp_c": 21.4, "humidity": 0.62 },
  "metadata":  { "location": "greenhouse-A", "firmware": "1.2.3" }
}
```

**Example (response — 201)**:

```
{
  "sensor_id": "sensor-greenhouse-01",
  "timestamp": "2026-12-22T11:34:17.001Z",
  "readings":  { "temp_c": 21.4, "humidity": 0.62 },
  "metadata":  { "location": "greenhouse-A", "firmware": "1.2.3" },
  "server_timestamp": "2026-12-22T11:34:17.023Z"
}
```

### Worker

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `worker_id` | string | yes | Caller-supplied at register time. |
| `registered_at` | ISO-8601 UTC | server-set | Set once at register. |
| `last_heartbeat` | ISO-8601 UTC \| null | server-set | Updated on PUT /health; `null` until first heartbeat. |
| `processed_count` | int | server-set | Latest value reported in a PUT /health body. `0` until first heartbeat. |
| `status` | enum | derived on read | `"active"` if `(now − last_heartbeat) ≤ staleness_seconds`, else `"inactive"`. |

**Example (GET /api/v1/workers item)**:

```
{
  "worker_id": "worker-ingest-03",
  "registered_at": "2026-12-22T11:00:00Z",
  "last_heartbeat": "2026-12-22T11:34:12Z",
  "processed_count": 48213,
  "status": "active"
}
```

### Throughput sample (internal; never exposed as an entity)

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `server_timestamp` | int ms epoch | yes | ZSET score. |
| `_id` | string (UUID) | yes | ZSET member uniqueness. |

## Redis keys

| Key | Type | Purpose | Member / Fields |
| --- | --- | --- | --- |
| `sensors` | SET | All known sensor IDs | sensor_id strings |
| `sensor:{id}:readings` | ZSET | Readings for one sensor | score = `timestamp` ms epoch; member = JSON blob `{ timestamp, server_timestamp, readings, metadata, _id }` |
| `workers` | SET | All registered worker IDs | worker_id strings |
| `worker:{id}` | HASH | Worker record | fields: `registered_at`, `last_heartbeat`, `processed_count` |
| `throughput` | ZSET | Ingest events in the window | score = server_ts ms; member = UUID |

All keys are unprefixed (single-tenant). No TTLs in v1.

## Relationships

- Sensor to Readings is 1-to-N. The `sensors` SET is the authoritative membership; range/latest queries check SET membership first (404) before `ZRANGE`.
- Worker is standalone. The scaling rule reads throughput (global) and worker count only.
- Throughput and Readings are deliberately decoupled. Throughput is counted at ingest regardless of which sensor; the scaling rule does not care about distribution across sensors in v1.
