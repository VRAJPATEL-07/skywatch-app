# SkyWatch

A real-time flight tracking and airport weather alerting platform, built to practice
containers, Kubernetes, Helm, GitOps (ArgoCD), CI/CD, Terraform and SRE basics.

> **Disclaimer:** SkyWatch is a learning project only. It is **not** for real flight
> operations, navigation or safety decisions. The default data is entirely simulated.

## Status

Week 1, Day 1: simulator and ingestor. Nothing else exists yet.

```
simulator ─► ingestor ─► Redis stream ─► (processor ─► Postgres ─► api ─► web: coming next)
```

## Quick start (Docker)

```bash
make up      # redis + ingestor
make peek    # see the stream filling with flights and weather
make logs
make down
```

Prometheus metrics: <http://localhost:8001/metrics> (`ingest_lag_seconds`,
`upstream_errors_total{source}`, `ingest_records_published_total{type}`).

## Run without Docker

```bash
cd services/ingestor
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest -q

docker run --rm -p 6379:6379 redis:7-alpine &   # any local Redis works
python -m ingestor
```

## Configuration (ingestor)

| Variable | Default | Meaning |
|---|---|---|
| `MODE` | `simulator` | `simulator` (live mode is not implemented yet) |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection |
| `STREAM_NAME` | `skywatch:events` | Stream to write to |
| `STREAM_MAXLEN` | `10000` | Approximate stream cap |
| `SIM_FLIGHTS` | `25` | Number of simulated aircraft |
| `SIM_SEED` | unset | Set for a reproducible simulation |
| `SIM_TIME_SCALE` | `60` | Simulated seconds per real second |
| `FLIGHT_INTERVAL_SEC` | `5` | Flight publish interval |
| `WEATHER_INTERVAL_SEC` | `60` | Weather publish interval |
| `METRICS_PORT` | `8001` | Prometheus endpoint |

## Layout

```
services/{ingestor,processor,api,web}/
scripts/   k6/   docs/   .github/workflows/
```

See [docs/decisions.md](docs/decisions.md) for the reasoning behind the main choices.
