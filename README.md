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

For local development, create a local environment file before starting the stack:

```bash
cp .env.example .env
```

On PowerShell, use `Copy-Item .env.example .env`. Set `POSTGRES_PASSWORD` in `.env` to a
unique, URL-safe random value (for example, 64 hexadecimal characters). Do not commit
`.env`; it is ignored by Git.

For an existing PostgreSQL volume, set `POSTGRES_PASSWORD` to the password already used by
the database role. Changing this value does not change the password stored in an initialized
database; using a different value without a coordinated database-role password change will
prevent the API and processor from connecting.

```bash
make up      # start the complete local stack
make peek    # see the stream filling with flights and weather
make logs
make down    # stop containers and preserve database data
```

The stack includes Redis, PostgreSQL, the ingestor, the processor, the API, and the web
dashboard. Open <http://localhost:8080>; set `WEB_HOST_PORT` to change the host port.
Only the web service is published in the default Compose configuration. The other services
communicate over Compose's private default network, and API routes are available through
the web entry point at `/api/...`.

Compose requires `POSTGRES_PASSWORD` from the local `.env` file and uses it to configure
PostgreSQL and the API/processor `DATABASE_URL` values. `make down` stops and removes the
containers and network while preserving the PostgreSQL named volume and its data.

> **Warning — destructive cleanup:** `make down-clean` permanently removes Compose-managed
> volumes, including the PostgreSQL volume and its database data. Use it only when you
> intentionally want to discard all persisted Compose data.

For local development that needs direct host access to the API, database, Redis, or service
metrics, opt into the development port override:

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build -d
```

The override restores the existing `API_HOST_PORT`, `POSTGRES_HOST_PORT`,
`REDIS_HOST_PORT`, `INGESTOR_METRICS_HOST_PORT`, and `PROCESSOR_METRICS_HOST_PORT`
bindings on `127.0.0.1`; it does not change service-to-service communication on the private
Compose network. Do not use it when you want the default web-only host exposure.

## Docker health, restart, and logs

Compose health checks cover Redis (`PING`), PostgreSQL (`pg_isready`), the ingestor (Redis
connectivity and recent successful publish lag from its local metrics endpoint), the
processor (database schema and Redis consumer group), the API (`/ready`), and the web
server (`/healthz`). They use only local services; none depends on an external network.
Startup waits for Redis and PostgreSQL before the processor, for the processor before the
API (the processor initializes the schema), and for the API before the web service.

All six services use `unless-stopped`. A health check only marks a container healthy or
unhealthy; Docker does **not** automatically restart a container solely because it becomes
unhealthy. The restart policy applies when its process exits. Check `docker compose ps` and
the service logs to diagnose either state.

All services use Docker's `json-file` driver, rotated at 10 MB per file with at most three
files per container. Inspect recent logs with:

```bash
docker compose logs --tail=100
docker compose logs --tail=100 api processor
docker compose logs -f web
```

The four application images retain multi-stage builds and run as non-root users. Compose
also enables `no-new-privileges`; it drops all capabilities from the four application
containers. PostgreSQL and Redis retain the capabilities needed by their official image
entrypoints during initialization and permission setup; their server processes run as
non-root users. Python images use the `3.12-slim-bookworm` base, the frontend builder uses
Node 22 on Alpine 3.22, and the Nginx runtime is pinned to 1.28.2. PostgreSQL and Redis use
major-version tags so compatible security patch updates remain available. The broad API and
processor build context excludes local environments, caches, tests, and secrets.

## PostgreSQL backup and restore

Keep backups outside the repository. The following PowerShell example creates a custom
format dump inside the PostgreSQL container, checks that `pg_restore` can read its archive
index, copies it to `$HOME\SkyWatchBackups`, and records a local checksum. It references the
container's environment variables rather than putting the database password in a command
or shell history. Run it against the same Compose project and options used for the database.

```powershell
$backupDirectory = Join-Path $HOME 'SkyWatchBackups'
New-Item -ItemType Directory -Force -Path $backupDirectory | Out-Null
$stamp = Get-Date -Format yyyyMMdd-HHmmss
$containerDump = "/tmp/skywatch-$stamp.dump"
$backupPath = Join-Path $backupDirectory "skywatch-$stamp.dump"

docker compose exec -T postgres sh -c 'PGPASSWORD="$POSTGRES_PASSWORD" pg_dump --username="$POSTGRES_USER" --dbname="$POSTGRES_DB" --format=custom --file="$1"' sh $containerDump
if ($LASTEXITCODE -ne 0) { throw 'pg_dump failed' }
docker compose exec -T postgres pg_restore --list $containerDump
if ($LASTEXITCODE -ne 0) { throw 'Backup archive verification failed' }
docker compose cp "postgres:$containerDump" $backupPath
if ($LASTEXITCODE -ne 0) { throw 'Copying the backup failed' }
Get-FileHash $backupPath -Algorithm SHA256
```

For a restore, first verify the backup file and copy it to the database container. Restore
only into a **new, unused database name**; do not target the existing `skywatch` database.
`createdb` fails if the chosen database already exists, and the restore command intentionally
does not use `--clean` or `--create`.

```powershell
$backupPath = Join-Path $HOME 'SkyWatchBackups\skywatch-REPLACE_WITH_TIMESTAMP.dump'
Get-FileHash $backupPath -Algorithm SHA256
docker compose cp $backupPath postgres:/tmp/skywatch-restore.dump
if ($LASTEXITCODE -ne 0) { throw 'Copying the backup failed' }
docker compose exec -T postgres pg_restore --list /tmp/skywatch-restore.dump
if ($LASTEXITCODE -ne 0) { throw 'Backup archive verification failed' }
docker compose exec -T postgres sh -c 'PGPASSWORD="$POSTGRES_PASSWORD" createdb --username="$POSTGRES_USER" skywatch_restore'
if ($LASTEXITCODE -ne 0) { throw 'Choose a new, unused restore database name' }
docker compose exec -T postgres sh -c 'PGPASSWORD="$POSTGRES_PASSWORD" pg_restore --exit-on-error --username="$POSTGRES_USER" --dbname=skywatch_restore --no-owner /tmp/skywatch-restore.dump'
if ($LASTEXITCODE -ne 0) { throw 'pg_restore failed' }
```

After restoring, verify the schema and expected row counts in the new database before using
it. Do not restore into or replace the existing database as part of routine validation.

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

## GitHub Actions CI

The `SkyWatch CI` workflow runs on pushes to every branch, pull requests targeting `main`,
and manual dispatch. It has independent backend, frontend, Compose-validation, and Docker
image-build jobs. Backend jobs test each Python 3.12 service and run Ruff; the frontend job
uses the lockfile with `npm ci`, runs Vitest, and builds the production bundle. Compose
validation checks production web-only publication and loopback-only development ports.
Buildx builds the four application images without pushing; Redis and PostgreSQL use official
prebuilt images and are validated through Compose. The workflow has no deployment steps or
credential requirements.

To see results on GitHub, open the repository's **Actions** tab and select **SkyWatch CI**.
Pull request runs also appear in the PR's **Checks** section. To run it manually, choose
**SkyWatch CI**, select a branch under **Run workflow**, and start the run. The workflow
definition in this branch has not been run on GitHub yet.

Reproduce the main checks locally from the repository root:

```powershell
python -m pip install -r services/ingestor/requirements-dev.txt
Push-Location services/ingestor
python -m pytest -q
python -m ruff check .
Pop-Location

python -m pip install -r services/processor/requirements-dev.txt
Push-Location services/processor
python -m pytest -q
python -m ruff check .
Pop-Location

python -m pip install -r services/api/requirements-dev.txt
Push-Location services/api
python -m pytest -q
python -m ruff check .
Pop-Location

Push-Location services/web
npm ci
npm test
npm run build
Pop-Location

$env:POSTGRES_PASSWORD = 'ci-compose-validation-not-a-secret'
docker compose -f docker-compose.yml config --quiet
docker compose -f docker-compose.yml -f docker-compose.dev.yml config --quiet
docker compose build
Remove-Item Env:POSTGRES_PASSWORD
```

The Compose value above is only a non-secret local validation placeholder. Compose config
and image-build checks do not start, stop, or recreate containers. Docker image builds use
the current Docker registry connection and may require registry access.

## Layout

```
services/{ingestor,processor,api,web}/
scripts/   k6/   docs/   .github/workflows/
```

See [docs/decisions.md](docs/decisions.md) for the reasoning behind the main choices.
