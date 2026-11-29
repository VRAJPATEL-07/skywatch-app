# SkyWatch

A real-time flight tracking and airport weather alerting platform, built to practice
containers, Kubernetes, Helm, GitOps (ArgoCD), CI/CD, Terraform and SRE basics.

> **Disclaimer:** SkyWatch is a learning project only. It is **not** for real flight
> operations, navigation or safety decisions. The default data is entirely simulated.

## Status

Current milestone: Week 1, Day 4 — Frontend and Nginx (VERIFIED). See
[docs/project-status.md](docs/project-status.md) for audited implementation and verification
status.

```
simulator ─► ingestor ─► Redis stream ─► processor ─► PostgreSQL ─► FastAPI ─► web
```

## Quick start (Docker)

```bash
make up      # start the complete local stack
make peek    # see the stream filling with flights and weather
make logs
make down
```

The stack includes Redis, PostgreSQL, the ingestor, the processor, the API, and the web
dashboard. Open <http://localhost:8080>; set `WEB_HOST_PORT` to change the host port.
Only the web service is published in the default Compose configuration. The other services
communicate over Compose's private default network, and API routes are available through
the web entry point at `/api/...`.

PostgreSQL uses a local-development-only password by default; override it with
`POSTGRES_PASSWORD` when needed. `make down` removes the development database volume.

For local development that needs direct host access to the API, database, Redis, or service
metrics, opt into the development port override:

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build -d
```

The override restores the existing `API_HOST_PORT`, `POSTGRES_HOST_PORT`,
`REDIS_HOST_PORT`, `INGESTOR_METRICS_HOST_PORT`, and `PROCESSOR_METRICS_HOST_PORT`
bindings. Do not use it when you want the production-style web-only host exposure.

## Day 4 frontend

The React, TypeScript, and Leaflet dashboard is built into a small, non-root Nginx image.
Nginx serves the static application, falls back to `index.html` for SPA routes, and proxies
relative `/api/...` requests to the `api:8000` service on the private Compose network. The
production bundle does not use Vite's development proxy.

The dashboard polls the existing FastAPI flight and dependency-status endpoints, displays
aircraft positions on OpenStreetMap tiles, and provides flight details and ICAO airport
weather briefings. Flight freshness is derived from the newest `observed_at` value and the
processor's `is_stale` flags; `/status` uses its actual `status`, `database`, and `redis`
fields. The dashboard is for simulated learning data, not operational use.

Run the production-style stack:

```bash
docker compose up --build -d
docker compose ps
```

If port 8080 is already occupied, choose another host port:

```powershell
$env:WEB_HOST_PORT = "18080"
docker compose up --build -d
```

For Vite development with a direct API connection, use the development override, then run:

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build -d
cd services/web
npm ci
npm run dev
```

Open <http://localhost:5173>. Vite's development server proxies relative `/api/...`
requests to `http://localhost:8000` and strips the `/api` prefix. If the API uses a
different host port, set `VITE_API_PROXY_TARGET` to its base URL before starting Vite.

Frontend checks:

```bash
cd services/web
npm test
npm run build
```

## Run without Docker

```bash
cd services/ingestor
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest -q

docker run --rm -p 6379:6379 redis:7-alpine &   # any local Redis works
python -m ingestor
```

## Configuration

Ingestor settings are listed in `services/ingestor/ingestor/config.py`. Processor settings
include `REDIS_URL`, `STREAM_NAME`, `CONSUMER_GROUP`, `CONSUMER_NAME`, `DATABASE_URL`,
`METRICS_PORT`, `BATCH_SIZE`, `BLOCK_MS`, `CLAIM_IDLE_MS`, and `STALE_AFTER_SECONDS`.
The processor uses Redis consumer groups, retries pending entries after the configured
idle interval, and acknowledges only after the PostgreSQL transaction succeeds.

## Development checks

Install the service-specific development requirements and run their tests and lint:

```bash
cd services/ingestor
python -m pip install -r requirements-dev.txt
python -m pytest -q
ruff check .

cd ../processor
python -m pip install -r requirements-dev.txt
python -m pytest -q
ruff check .

cd ../api
python -m pip install -r requirements-dev.txt
python -m pytest -q
ruff check .
```

For the local integration stack, run `docker compose up --build -d`, then inspect
`docker compose ps` and `docker compose logs web api processor`.

## Layout

```
services/{ingestor,processor,api,web}/
scripts/   k6/   docs/   .github/workflows/
```

See [docs/decisions.md](docs/decisions.md) for the reasoning behind the main choices.
