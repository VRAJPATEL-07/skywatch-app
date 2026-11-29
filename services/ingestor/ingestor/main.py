"""Ingestor entrypoint: simulate data and publish it to a Redis stream."""
from __future__ import annotations

import logging
import signal
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

import redis
from prometheus_client import start_http_server

from .config import Settings
from .metrics import PUBLISH_ERRORS, LagTracker, bind_lag_gauge
from .publisher import StreamPublisher
from .simulator import FlightSimulator, WeatherSimulator

log = logging.getLogger("ingestor")

MAX_BACKOFF_SEC = 30.0


@dataclass
class IngestState:
    """Mutable loop state, kept in one place so run_once is easy to test."""

    last_tick: float | None = None
    next_weather_at: float = 0.0
    consecutive_failures: int = 0


def run_once(
    settings: Settings,
    publisher: StreamPublisher,
    flights: FlightSimulator,
    weather: WeatherSimulator,
    tracker: LagTracker,
    state: IngestState,
    now: float,
) -> bool:
    """One ingest cycle. Returns True on success, False if Redis failed."""
    dt = 0.0 if state.last_tick is None else max(0.0, now - state.last_tick)
    try:
        if now >= state.next_weather_at:
            publisher.publish("weather", weather.observe(now))
            state.next_weather_at = now + settings.weather_interval_sec
        publisher.publish("flight", flights.tick(dt, now))
    except redis.RedisError as exc:
        PUBLISH_ERRORS.inc()
        state.consecutive_failures += 1
        log.warning("publish failed (%d in a row): %s", state.consecutive_failures, exc)
        return False
    state.last_tick = now
    state.consecutive_failures = 0
    tracker.mark_success()
    return True


def backoff_seconds(consecutive_failures: int) -> float:
    """1s, 2s, 4s ... capped at MAX_BACKOFF_SEC."""
    return min(MAX_BACKOFF_SEC, float(2 ** max(0, consecutive_failures - 1)))


def run_loop(
    settings: Settings,
    client: redis.Redis,
    stop: threading.Event,
    clock: Callable[[], float] = time.time,
) -> None:
    publisher = StreamPublisher(client, settings.stream_name, settings.stream_maxlen)
    flights = FlightSimulator(
        settings.sim_flights, seed=settings.sim_seed, time_scale=settings.sim_time_scale
    )
    weather = WeatherSimulator(seed=settings.sim_seed)
    tracker = LagTracker(clock)
    bind_lag_gauge(tracker)
    state = IngestState()

    log.info(
        "ingesting %d simulated flights every %.1fs into %r",
        settings.sim_flights, settings.flight_interval_sec, settings.stream_name,
    )
    while not stop.is_set():
        ok = run_once(settings, publisher, flights, weather, tracker, state, clock())
        wait = settings.flight_interval_sec if ok else backoff_seconds(state.consecutive_failures)
        stop.wait(wait)
    log.info("stopped")


def main() -> int:
    settings = Settings.from_env()
    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    if settings.mode == "live":
        log.error("MODE=live is not implemented yet; use MODE=simulator")
        return 2

    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())

    start_http_server(settings.metrics_port)
    log.info("metrics on :%d/metrics", settings.metrics_port)

    client = redis.Redis.from_url(
        settings.redis_url,
        decode_responses=True,
        socket_timeout=5,
        socket_connect_timeout=5,
        health_check_interval=30,
    )
    run_loop(settings, client, stop)
    return 0


if __name__ == "__main__":
    sys.exit(main())
