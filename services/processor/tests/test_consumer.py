import json

import fakeredis
import psycopg

from processor.consumer import StreamConsumer, refresh_state

STREAM = "test:events"
GROUP = "test-processors"


def _flight():
    return {
        "id": "abc123",
        "callsign": "SKY123",
        "lat": 40.1,
        "lon": -73.2,
        "altitude_ft": 32000,
        "speed_kts": 450,
        "heading": 90,
        "origin": "KJFK",
        "dest": "KBOS",
        "observed_at": 1_700_000_000,
    }


def _consumer(client, database):
    client.xgroup_create(STREAM, GROUP, id="0-0", mkstream=True)
    return StreamConsumer(client, database, STREAM, GROUP, "test-consumer", claim_idle_ms=0)


def test_acknowledges_only_after_persistence_succeeds():
    client = fakeredis.FakeRedis(decode_responses=True)

    class Database:
        fail = True
        reconnects = 0

        def persist_flight(self, data):
            if self.fail:
                raise psycopg.OperationalError("database temporarily unavailable")

        def reconnect(self):
            self.reconnects += 1

        def persist_weather(self, data):
            return 0

        def update_stale_flights(self, stale_after_seconds):
            return 0

    database = Database()
    consumer = _consumer(client, database)
    message_id = client.xadd(STREAM, {"type": "flight", "data": json.dumps(_flight())})
    entry = client.xreadgroup(GROUP, "test-consumer", {STREAM: ">"})[0][1][0]

    assert consumer.process_entry(*entry) is False
    assert client.xpending(STREAM, GROUP)["pending"] == 1
    assert database.reconnects == 1

    database.fail = False
    assert consumer.process_entry(*entry) is True
    assert client.xpending(STREAM, GROUP)["pending"] == 0
    assert message_id == entry[0]


def test_invalid_event_remains_pending_for_recovery():
    client = fakeredis.FakeRedis(decode_responses=True)

    class Database:
        def persist_flight(self, data):
            raise AssertionError("invalid event reached persistence")

        def persist_weather(self, data):
            return 0

        def update_stale_flights(self, stale_after_seconds):
            return 0

    consumer = _consumer(client, Database())
    client.xadd(STREAM, {"type": "flight", "data": "{}"})
    entry = client.xreadgroup(GROUP, "test-consumer", {STREAM: ">"})[0][1][0]

    assert consumer.process_entry(*entry) is False
    assert client.xpending(STREAM, GROUP)["pending"] == 1


def test_poll_recovers_pending_entry_from_another_consumer():
    client = fakeredis.FakeRedis(decode_responses=True)

    class Database:
        def __init__(self):
            self.persisted = []

        def persist_flight(self, data):
            self.persisted.append(data["id"])

        def persist_weather(self, data):
            return 0

        def update_stale_flights(self, stale_after_seconds):
            return 0

    database = Database()
    _consumer(client, database)
    client.xadd(STREAM, {"type": "flight", "data": json.dumps(_flight())})
    client.xreadgroup(GROUP, "test-consumer", {STREAM: ">"})
    recovery_consumer = StreamConsumer(
        client,
        database,
        STREAM,
        GROUP,
        "recovery-consumer",
        claim_idle_ms=0,
    )

    assert recovery_consumer.poll_once() == 1
    assert database.persisted == ["abc123"]
    assert client.xpending(STREAM, GROUP)["pending"] == 0


def test_refreshes_stale_flight_metric():
    updates = []

    class Database:
        def update_stale_flights(self, stale_after_seconds):
            assert stale_after_seconds == 60
            return 3

    refresh_state(Database(), 60, updates.append)
    assert updates == [3]
