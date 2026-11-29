"""Redis consumer-group polling and acknowledge-after-persistence processing."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any, Protocol

import psycopg
import redis

from .events import decode_event
from .metrics import (
    EVENTS_PROCESSED,
    LOW_VISIBILITY_AIRPORTS,
    PROCESSING_ERRORS,
    STALE_FLIGHTS,
)

log = logging.getLogger("processor")


class ProcessorDatabase(Protocol):
    def persist_flight(self, data: dict[str, Any]) -> None: ...

    def persist_weather(self, data: dict[str, Any]) -> int: ...

    def update_stale_flights(self, stale_after_seconds: int) -> int: ...

    def reconnect(self) -> None: ...


class StreamConsumer:
    def __init__(
        self,
        client: redis.Redis,
        database: ProcessorDatabase,
        stream: str,
        group: str,
        consumer: str,
        batch_size: int = 100,
        block_ms: int = 1000,
        claim_idle_ms: int = 60_000,
    ) -> None:
        self._client = client
        self._database = database
        self._stream = stream
        self._group = group
        self._consumer = consumer
        self._batch_size = batch_size
        self._block_ms = block_ms
        self._claim_idle_ms = claim_idle_ms
        self._claim_cursor = "0-0"

    def ensure_group(self) -> None:
        try:
            self._client.xgroup_create(self._stream, self._group, id="0-0", mkstream=True)
        except redis.ResponseError as exc:
            if "BUSYGROUP" not in str(exc):
                raise

    def poll_once(self) -> int:
        cursor, claimed, _ = self._client.xautoclaim(
            self._stream,
            self._group,
            self._consumer,
            min_idle_time=self._claim_idle_ms,
            start_id=self._claim_cursor,
            count=self._batch_size,
        )
        self._claim_cursor = cursor
        if claimed:
            entries = claimed
        else:
            response = self._client.xreadgroup(
                self._group,
                self._consumer,
                {self._stream: ">"},
                count=self._batch_size,
                block=self._block_ms,
            )
            entries = response[0][1] if response else []
        for message_id, fields in entries:
            self.process_entry(message_id, fields)
        return len(entries)

    def process_entry(self, message_id: str, fields: dict[str, str]) -> bool:
        try:
            event = decode_event(fields)
            if event.kind == "flight":
                self._database.persist_flight(event.data)
            else:
                low_visibility_count = self._database.persist_weather(event.data)
                LOW_VISIBILITY_AIRPORTS.set(low_visibility_count)
        except (ValueError, TypeError, KeyError):
            PROCESSING_ERRORS.inc()
            log.exception("could not persist stream entry %s; leaving it pending", message_id)
            return False
        except psycopg.Error as exc:
            PROCESSING_ERRORS.inc()
            log.exception("could not persist stream entry %s; leaving it pending", message_id)
            if isinstance(exc, (psycopg.OperationalError, psycopg.InterfaceError)):
                self._database.reconnect()
            return False

        self._client.xack(self._stream, self._group, message_id)
        EVENTS_PROCESSED.labels(type=event.kind).inc()
        return True


def refresh_state(
    database: ProcessorDatabase,
    stale_after_seconds: int,
    set_stale: Callable[[int], None] = STALE_FLIGHTS.set,
) -> None:
    set_stale(database.update_stale_flights(stale_after_seconds))
