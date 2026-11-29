"""Prometheus metrics for the processor."""

from prometheus_client import Counter, Gauge

EVENTS_PROCESSED = Counter(
    "processor_events_processed_total",
    "Redis stream events successfully persisted and acknowledged.",
    ["type"],
)
PROCESSING_ERRORS = Counter(
    "processor_errors_total",
    "Events that could not be persisted and acknowledged.",
)
STALE_FLIGHTS = Gauge(
    "stale_flights",
    "Flights whose last observation is older than the configured stale threshold.",
)
LOW_VISIBILITY_AIRPORTS = Gauge(
    "low_visibility_airports",
    "Airports whose latest observation has visibility below 3 statute miles.",
)

for _kind in ("flight", "weather"):
    EVENTS_PROCESSED.labels(type=_kind)
