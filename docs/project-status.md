# SkyWatch Project Status

Last audited: 2026-11-29

## Current milestone

**Week 1, Day 3 — FastAPI: VERIFIED**

## Milestones

| Milestone | Status | Evidence |
|---|---|---|
| Day 1 — Simulator and ingestor | VERIFIED | 34 ingestor tests pass; freshly built ingestor and processor exchanged flight/weather events through Redis during the Compose runtime check. |
| Day 2 — Processor and PostgreSQL | VERIFIED | 16 processor tests pass; Compose runtime persisted flight/weather rows, acknowledged events, and reported zero consumer lag and pending messages. |
| Day 3 — FastAPI | VERIFIED | 10 API tests pass; Docker API image builds; live health, readiness, flight, airport briefing, status, and metrics endpoints were exercised. |
| Day 4 — Frontend and Nginx | NOT STARTED | No frontend implementation exists. |
| Day 5 — Docker and application quality | IN PROGRESS | Day 1/2 services use multi-stage, non-root images and Compose health checks for dependencies; broader application checks and pre-commit setup remain. |
| Week 2 — Kubernetes and CI | NOT STARTED | No Kubernetes, Helm, or CI implementation exists. |
| Week 3 — GitOps and security | NOT STARTED | No ArgoCD or policy implementation exists. |
| Week 4 — Observability and SRE | NOT STARTED | Application Prometheus metrics exist; the planned monitoring stack and SRE work do not. |
| Week 5 — AWS demonstration | NOT STARTED | No AWS/Terraform implementation exists. |

## Day 2 component status

| Component | Status | Evidence / notes |
|---|---|---|
| PostgreSQL schema and airport reference data | VERIFIED | Runtime database contains the schema and all 10 configured airports. |
| Idempotent flight and weather writes | VERIFIED | Upserts only apply newer observations; focused SQL tests pass and runtime rows were persisted. |
| Redis consumer group and pending-message reclaim | VERIFIED | Recovery tests pass; runtime group showed `lag=0` and `pending=0`. |
| Acknowledge only after successful persistence | VERIFIED | Failure test confirms a failed write remains pending and is acknowledged on retry. |
| PostgreSQL connection recovery | VERIFIED | Connection error invokes reconnect while retaining the pending event; regression test passes. |
| Stale-flight detection (60 seconds) | VERIFIED | After restarting the simulator, runtime checks showed its 25 prior aircraft marked stale while the 25 current aircraft remained fresh. |
| Low-visibility detection | VERIFIED | Unit persistence test and runtime metric/database checks exercised the low-visibility state. |
| Processor metrics and non-root container | VERIFIED | `/metrics` responded; built container ran as UID/GID 10001. |
| Compose service integration | VERIFIED | PostgreSQL, Redis, ingestor, and processor were healthy/running; live flight/weather records reached PostgreSQL. |

## Day 3 component status

| Component | Status | Evidence / notes |
|---|---|---|
| Flight list and detail endpoints | VERIFIED | Tests and live requests passed; list limit is validated and missing flights return 404. |
| Airport briefing and weather alert | VERIFIED | Tests and live `KJFK` briefing request returned airport and current simulated weather. |
| Status, health, and readiness | VERIFIED | Live endpoints returned healthy dependencies; readiness verifies the processor-created tables and Redis connectivity. |
| Prometheus metrics | VERIFIED | Live `/metrics` returned API request and duration metrics; labels use route templates to avoid per-flight cardinality. |
| API Docker image and Compose startup | VERIFIED | Image built; API container became healthy after processor schema readiness. |
| API tests | VERIFIED | 10 focused tests passed. |

## Tests and verification

- `python -m pytest -q` in `services/ingestor`: **34 passed**.
- `python -m pytest -q` in `services/processor`: **16 passed**.
- `python -m pytest -q` in `services/api`: **10 passed** (one upstream Starlette pending-deprecation warning).
- `python -m ruff check services\ingestor services\processor`: **passed**.
- `python -m ruff check services\api services\processor services\ingestor`: **passed**.
- `python -m ruff format --check services\api services\processor`: **19 files already formatted**.
- `docker compose config -q`: **passed**.
- `docker compose build api processor ingestor`: **passed**.
- `docker compose up --build -d` from the canonical clone: **passed** using alternate host ports to avoid stopping an already running SkyWatch stack.
- Live `/health`, `/ready`, `/status`, `/flights`, `/flights/{id}`, `/airports/KJFK/briefing`, and `/metrics` requests: **passed**.
- Runtime checks confirmed 10 airport rows, 50 flight rows (25 current and 25 stale from the prior simulator process), 10 weather rows, recent flight observations, zero processor errors, and a Redis consumer group with zero lag and pending entries.
- Canonical runtime check confirmed 10 airports, 25 flights, 10 weather rows, and a Redis group with zero lag and pending entries.

## In progress

- Day 5 application-wide quality work, including the frontend and broader cross-service quality checks.

## Blocked milestones

- None.

## Missing components

- Day 4 Leaflet frontend, airport briefing panel, and Nginx reverse proxy.
- Remaining roadmap infrastructure and operations work, which is intentionally deferred.

## Known issues and audit limitations

- `skywatch-app-connected` is the canonical repository; the original and backup folders remain untouched safety copies.
- Existing ingestor files pass Ruff lint but are not all Ruff-formatted; they were not reformatted as an unrelated change during the Day 2 implementation.
- PostgreSQL Compose credentials are for local development only. Set `POSTGRES_PASSWORD` to a non-default value for local use; no production credential handling is implemented.
- Compose host ports can be overridden with `API_HOST_PORT`, `POSTGRES_HOST_PORT`, `REDIS_HOST_PORT`, `INGESTOR_METRICS_HOST_PORT`, and `PROCESSOR_METRICS_HOST_PORT` when another local stack uses the defaults.

## Next recommended task

Start **Day 4 — Frontend and Nginx**: add the Leaflet map, airport briefing panel, stale-data banner, and reverse proxy.
