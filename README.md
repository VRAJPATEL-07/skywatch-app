# SkyWatch

A real-time flight tracking and airport weather alerting platform, built to practice
containers, Kubernetes, Helm, GitOps (ArgoCD), CI/CD, Terraform and SRE basics.

> **Disclaimer:** SkyWatch is a learning project only. It is **not** for real flight
> operations, navigation or safety decisions. The default data is entirely simulated.

## Status

Current milestone: Week 1, Day 2 — processor and PostgreSQL. See
[docs/project-status.md](docs/project-status.md) for audited implementation and verification
status.

```
simulator ─► ingestor ─► Redis stream ─► processor ─► PostgreSQL ─► (API and web: next)
```

## Quick start (Docker)

```bash
make up      # redis + ingestor
make peek    # see the stream filling with flights and weather
make logs
make down
```

The local stack includes Redis, PostgreSQL, the ingestor, and the processor. PostgreSQL
uses a local-development-only password by default; override it with `POSTGRES_PASSWORD`
when needed. `make down` removes the development database volume.

Prometheus metrics:

- Ingestor: <http://localhost:8001/metrics> (`ingest_lag_seconds`,
  `upstream_errors_total{source}`, `ingest_records_published_total{type}`)
- Processor: <http://localhost:8002/metrics> (`processor_events_processed_total`,
  `processor_errors_total`, `stale_flights`, `low_visibility_airports`)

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
```

For the local integration stack, run `docker compose up --build -d`, then inspect
`docker compose ps` and `docker compose logs processor`. The API and frontend are not
implemented yet.

## Layout

```
services/{ingestor,processor,api,web}/
scripts/   k6/   docs/   .github/workflows/
```

See [docs/decisions.md](docs/decisions.md) for the reasoning behind the main choices.
