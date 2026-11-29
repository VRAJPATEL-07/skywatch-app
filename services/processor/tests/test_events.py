import json

import pytest

from processor.events import decode_event


def test_decodes_flight_event():
    flight = {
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

    assert decode_event({"type": "flight", "data": json.dumps(flight)}).data == flight


@pytest.mark.parametrize(
    "fields",
    [
        {"type": "unknown", "data": "{}"},
        {"type": "flight", "data": "not-json"},
        {"type": "flight", "data": '{"id": "x", "lat": 91}'},
        {"type": "weather", "data": "[]"},
    ],
)
def test_rejects_malformed_or_invalid_events(fields):
    with pytest.raises(ValueError):
        decode_event(fields)
