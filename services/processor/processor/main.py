"""Processor service entry point."""

from __future__ import annotations

import logging
import signal
import threading

import redis
from prometheus_client import start_http_server

from .config import Settings
from .consumer import StreamConsumer, refresh_state
from .database import Database

log = logging.getLogger("processor")


def main() -> int:
    settings = Settings.from_env()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())

    client = redis.Redis.from_url(
        settings.redis_url,
        decode_responses=True,
        socket_timeout=5,
        socket_connect_timeout=5,
        health_check_interval=30,
    )
    database = Database(settings.database_url)
    try:
        database.initialize()
        consumer = StreamConsumer(
            client,
            database,
            settings.stream_name,
            settings.consumer_group,
            settings.consumer_name,
            settings.batch_size,
            settings.block_ms,
            settings.claim_idle_ms,
        )
        consumer.ensure_group()
        start_http_server(settings.metrics_port)
        log.info(
            "consuming %r as %r in group %r",
            settings.stream_name,
            settings.consumer_name,
            settings.consumer_group,
        )
        while not stop.is_set():
            consumer.poll_once()
            refresh_state(database, settings.stale_after_seconds)
    finally:
        client.close()
        database.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
