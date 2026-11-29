"""Prometheus metrics for the ingestor."""
from __future__ import annotations

import threading
import time
from collections.abc import Callable

from prometheus_client import Counter, Gauge

UPSTREAM_SOURCES = ("opensky", "noaa_awc")

INGEST_LAG = Gauge(
    "ingest_lag_seconds",
    "Seconds since the last successful publish to the stream.",
)
UPSTREAM_ERRORS = Counter(
    "upstream_errors_total",
    "Errors talking to an external data source.",
    ["source"],
)
PUBLISH_ERRORS = Counter(
    "publish_errors_total",
    "Failed attempts to write to the Redis stream.",
)
RECORDS_PUBLISHED = Counter(
    "ingest_records_published_total",
    "Records written to the stream.",
    ["type"],
)

# Create the labelled series at 0 so they exist before the first error.
for _source in UPSTREAM_SOURCES:
    UPSTREAM_ERRORS.labels(source=_source)
for _kind in ("flight", "weather"):
    RECORDS_PUBLISHED.labels(type=_kind)


class LagTracker:
    """Tracks when the last successful publish happened.

    Lag is measured from process start until the first success, so an
    ingestor that never manages to publish still shows a growing lag.
    """

    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self._clock = clock
        self._last_success = clock()
        self._lock = threading.Lock()

    def mark_success(self) -> None:
        with self._lock:
            self._last_success = self._clock()

    def lag(self) -> float:
        with self._lock:
            return max(0.0, self._clock() - self._last_success)


def bind_lag_gauge(tracker: LagTracker) -> None:
    """Make `ingest_lag_seconds` computed at scrape time from the tracker."""
    INGEST_LAG.set_function(tracker.lag)
