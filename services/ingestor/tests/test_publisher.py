import json

import redis

from ingestor.config import Settings
from ingestor.main import IngestState, backoff_seconds, run_once
from ingestor.metrics import LagTracker
from ingestor.publisher import StreamPublisher
from ingestor.simulator import FlightSimulator, WeatherSimulator

STREAM = "test:events"


def test_publish_writes_json_entries(redis_client):
    pub = StreamPublisher(redis_client, STREAM, maxlen=100)
    pub.publish("flight", [{"id": "abc123", "lat": 1.5}, {"id": "def456", "lat": 2.5}])

    entries = redis_client.xrange(STREAM)
    assert len(entries) == 2
    _, fields = entries[0]
    assert fields["type"] == "flight"
    assert json.loads(fields["data"]) == {"id": "abc123", "lat": 1.5}


def test_publish_nothing_is_a_noop(redis_client):
    assert StreamPublisher(redis_client, STREAM).publish("flight", []) == 0
    assert redis_client.xlen(STREAM) == 0


def test_stream_is_trimmed_to_maxlen(redis_client):
    pub = StreamPublisher(redis_client, STREAM, maxlen=10, approximate=False)
    pub.publish("flight", [{"n": i} for i in range(50)])
    assert redis_client.xlen(STREAM) == 10


# ---- run_once ---------------------------------------------------------------
def _parts(redis_client, **overrides):
    settings = Settings(stream_name=STREAM, **overrides)
    return (
        settings,
        StreamPublisher(redis_client, STREAM, settings.stream_maxlen),
        FlightSimulator(5, seed=1),
        WeatherSimulator(seed=1),
        LagTracker(),
        IngestState(),
    )


def test_run_once_publishes_weather_then_flights(redis_client):
    settings, pub, flights, weather, tracker, state = _parts(redis_client)
    assert run_once(settings, pub, flights, weather, tracker, state, now=1000.0) is True

    types = [f["type"] for _, f in redis_client.xrange(STREAM)]
    assert types.count("flight") == 5
    assert types.count("weather") == 10  # one per airport


def test_weather_is_published_on_its_own_slower_schedule(redis_client):
    settings, pub, flights, weather, tracker, state = _parts(
        redis_client, weather_interval_sec=60
    )
    for now in (1000.0, 1005.0, 1010.0):
        run_once(settings, pub, flights, weather, tracker, state, now)
    types = [f["type"] for _, f in redis_client.xrange(STREAM)]
    assert types.count("weather") == 10  # only the first cycle
    assert types.count("flight") == 15

    run_once(settings, pub, flights, weather, tracker, state, now=1061.0)
    types = [f["type"] for _, f in redis_client.xrange(STREAM)]
    assert types.count("weather") == 20


def test_run_once_survives_redis_failure_and_resets_after_recovery(redis_client):
    settings, pub, flights, weather, tracker, state = _parts(redis_client)

    class Down:
        def pipeline(self, *a, **k):
            raise redis.ConnectionError("redis is down")

    broken = StreamPublisher(Down(), STREAM)
    assert run_once(settings, broken, flights, weather, tracker, state, now=1.0) is False
    assert run_once(settings, broken, flights, weather, tracker, state, now=2.0) is False
    assert state.consecutive_failures == 2

    assert run_once(settings, pub, flights, weather, tracker, state, now=3.0) is True
    assert state.consecutive_failures == 0


def test_backoff_doubles_and_is_capped():
    assert [backoff_seconds(n) for n in (1, 2, 3, 4)] == [1, 2, 4, 8]
    assert backoff_seconds(50) == 30


# ---- lag tracker ------------------------------------------------------------
def test_lag_grows_until_a_success_resets_it():
    clock = {"t": 100.0}
    tracker = LagTracker(clock=lambda: clock["t"])
    clock["t"] = 145.0
    assert tracker.lag() == 45.0
    tracker.mark_success()
    assert tracker.lag() == 0.0
    clock["t"] = 220.0
    assert tracker.lag() == 75.0
