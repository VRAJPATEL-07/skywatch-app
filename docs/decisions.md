# Decisions

Short notes on why things are the way they are. Newest at the bottom.

## 1. GitHub, not GitLab
The goal is public repos that a stranger (or recruiter) can follow. GitHub Actions
is free for public repos, GHCR and the GitHub-to-AWS OIDC flow are free and well
documented, and GitHub is where most reviewers will look.

## 2. Simulator first, live data optional
The demo must never depend on an outside API being up, rate limiting me, or changing
its terms. The ingestor runs in `MODE=simulator` by default. Live mode
(OpenSky / NOAA AWC) is a later add-on and needs a read of each provider's current
terms first.

## 3. Redis Streams between ingestor and processor
A stream with a consumer group gives replay, acknowledgement and back-pressure
without extra infrastructure. The ingestor never talks to Postgres, so each service
has one job and can be scaled or killed independently.

## 4. `ingest_lag_seconds` is computed at scrape time
It is "now minus the last successful publish", evaluated whenever Prometheus
scrapes. If the ingestor hangs or its upstream stops answering, the number keeps
growing instead of freezing at its last value. (If the pod is gone entirely the
series disappears, so the Week 4 alert also needs an `absent()` clause.)

## 5. Simulated time runs faster than real time
`SIM_TIME_SCALE=60` makes aircraft cover one simulated minute per real second so the
map visibly moves during a short demo. Reported speeds stay realistic.
