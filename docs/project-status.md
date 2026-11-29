# SkyWatch Project Status

Last audited: 2026-11-29

## Current milestone

**Week 1, Day 6 — GitHub Actions CI: IMPLEMENTED, FIRST RUN PENDING**

## Milestones

| Milestone | Status | Evidence |
|---|---|---|
| Day 1 — Simulator and ingestor | VERIFIED | 34 ingestor tests pass; freshly built ingestor and processor exchanged flight/weather events through Redis during the Compose runtime check. |
| Day 2 — Processor and PostgreSQL | VERIFIED | 16 processor tests pass; Compose runtime persisted flight/weather rows, acknowledged events, and reported zero consumer lag and pending messages. |
| Day 3 — FastAPI | VERIFIED | 10 API tests pass; Docker API image builds; live health, readiness, flight, airport briefing, status, and metrics endpoints were exercised. |
| Day 4 — Frontend and Nginx | VERIFIED | Frontend tests/build, Nginx image, Compose startup, health and SPA checks, and all required API proxy routes passed. |
| Day 5 — Docker and application quality | VERIFIED | Development ports bind to loopback; all services have health checks, restart policies, and bounded JSON logs; application containers run non-root with reduced capabilities; Compose configuration, application tests, and build-only image validation pass. |
| Day 6 — GitHub Actions CI | IMPLEMENTED, NOT RUN | `.github/workflows/ci.yml` covers backend tests/Ruff, frontend tests/build, Compose checks, and build-only Buildx image validation. The first GitHub-hosted run is pending. |
| Week 2 — Kubernetes and CI | PARTIALLY COMPLETE | Day 6 CI is implemented; Kubernetes and Helm work has not started. |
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

## Day 4 component status

| Component | Status | Evidence / notes |
|---|---|---|
| Flight map and marker selection | VERIFIED | Browser check rendered 50 API-backed aircraft markers over OpenStreetMap tiles; clicking a marker opened its popup and selected its flight details. |
| Flight list and details | VERIFIED | Uses the existing `/flights` response contract; loading, empty, search, retry, and refresh-error states are implemented. |
| Airport weather briefing | VERIFIED | ICAO lookup uses `/airports/{icao}/briefing`; missing weather and API errors are represented without fabricated values. |
| Dependency status and freshness | VERIFIED | Reads `/status` fields (`status`, `database`, `redis`); latest flight `observed_at` and `is_stale` drive the freshness indicator and 60-second stale warning. |
| Frontend tests and production build | VERIFIED | `npm test` and `npm run build` passed; `npm audit` reported zero vulnerabilities. |
| Nginx reverse proxy and Compose web service | VERIFIED | Nginx serves the SPA on container port 8080, proxies `/api/` to `api:8000`, and passes health, SPA, API, and upstream-error checks. |

## Tests and verification

- `npm test` in `services/web`: **7 passed** (API client relative-path/status/error cases and flight freshness thresholds).
- `npm run build` in `services/web`: **passed** TypeScript project build and Vite production bundle.
- `npm ci` in `services/web`: **passed** from the package lockfile; zero dependency advisories.
- `npm audit` in `services/web`: **0 vulnerabilities**.
- Live Vite proxy checks: **passed** for `/api/status`, `/api/flights`, and `/api/airports/KJFK/briefing` against the Compose API on an alternate host port.
- Browser check: **passed** with API-backed flight markers, marker-to-detail selection, KJFK weather/alert details, and a 320px layout without horizontal overflow; production Compose rendered 75 current flight entries.
- `docker compose config -q`: **passed**; default configuration publishes only the web port (8080).
- `docker compose -f docker-compose.yml -f docker-compose.dev.yml config -q`: **passed**; development override retains direct host ports.
- `docker compose build web`: **passed**; Node build stage and Nginx runtime image built successfully.
- `docker compose up --build -d`: **blocked by host port 8080 already being in use**. Full stack startup then **passed** with `WEB_HOST_PORT=18080`; all health-checked services were healthy.
- Nginx container health and `GET /`, `GET /flights/live` SPA fallback: **passed** (HTTP 200).
- Nginx-proxied `/api/flights?limit=1`, `/api/status`, and `/api/airports/KJFK/briefing`: **passed**; status fields were all `ok`, and the briefing included weather.
- API error behavior through Nginx: **passed**; FastAPI 404 remained a JSON 404, API downtime returned the configured JSON 503, and API recovery restored proxy responses.
- Production bundle inspection: **passed**; API requests remain relative `/api/...` paths and contain no Vite localhost proxy target.
- Runtime inspection: web image is **22.1 MB**, runs as UID/GID **101:101**, and shares the Compose default network with API. Only the web container has a host-published port.
- `python -m pytest -q` in `services/ingestor`: **34 passed**.
- `python -m pytest -q` in `services/processor`: **17 passed** (latest run).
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
- Day 5 backend checks: ingestor **34 passed**, processor **17 passed**, API **10 passed**.
- Day 5 frontend checks: **7 tests passed** and TypeScript/Vite production build **passed**.
- Day 5 Ruff check across API, processor, and ingestor: **passed**. ESLint is not configured in the frontend package.
- Day 5 Compose validation with a temporary non-secret validation value: **passed** for the production-only web port and the development override's five loopback-bound ports.
- Day 5 Docker security config checks: **passed** for all six health checks, restart policies, JSON log rotation, and `no-new-privileges`; API/processor/ingestor/web also drop all capabilities.
- Day 5 `docker compose build`: initial attempt was blocked by a Docker Hub HTTPS-client transport error; a later build-only attempt completed successfully for all four locally built application images.
- No Day 5 command started, stopped, or replaced containers; PostgreSQL volume metadata remained unchanged.

## Day 6 GitHub Actions CI

- Workflow: `.github/workflows/ci.yml`.
- Triggers: pushes to any branch, pull requests targeting `main`, and manual dispatch.
- Independent jobs cover each Python 3.12 service's pytest/Ruff checks, frontend `npm ci`/tests/build, production and development Compose assertions, and Buildx builds for the four locally built application images.
- Redis and PostgreSQL are official prebuilt images; their Compose configuration is validated without inventing Dockerfiles. Build jobs do not push images.
- Local YAML parsing passed, but the workflow has **not** run on GitHub. Do not treat the workflow as CI-passed until the first GitHub Actions run succeeds.
- View results in the repository's **Actions** tab under **SkyWatch CI**, or in the **Checks** section of a pull request. Local reproduction commands are in the README's GitHub Actions CI section.
- To reproduce locally: from each backend service directory, install `requirements-dev.txt` and run `python -m pytest -q` plus `python -m ruff check .`; from `services/web`, run `npm ci`, `npm test`, and `npm run build`. From the repository root, set a temporary validation-only `POSTGRES_PASSWORD`, run `docker compose -f docker-compose.yml config --quiet`, then run the same command with `-f docker-compose.dev.yml` added and `docker compose build`.

## In progress

- Day 6's first GitHub-hosted workflow run is pending a push, pull request, or manual dispatch.

## Blocked milestones

- None.

## Missing components

- Remaining roadmap infrastructure and operations work, which is intentionally deferred.

## Known issues and audit limitations

- Current checkout is `skywatch-app` on `day-5-docker-quality`; changes remain uncommitted.
- Existing ingestor files pass Ruff lint but are not all Ruff-formatted; they were not reformatted as an unrelated change during the Day 2 implementation.
- PostgreSQL Compose credentials are for local development only. Set `POSTGRES_PASSWORD` in the ignored `.env` file; Compose has no password fallback. Existing database volumes retain their current role password, so changing the local value requires a coordinated password migration. No production credential handling is implemented.
- The default Compose stack publishes only `WEB_HOST_PORT` (8080). The development override publishes the API, database, Redis, and metrics on loopback only; internal Compose service communication remains on its private network.

## Next recommended task

Push this branch or open a pull request targeting `main`, then review the first **SkyWatch CI** run in GitHub Actions.
