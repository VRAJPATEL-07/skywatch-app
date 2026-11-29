from datetime import UTC, datetime

from processor import database


class _Result:
    def fetchone(self):
        return (2,)


class _Connection:
    def __init__(self):
        self.statements = []

    def transaction(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def execute(self, statement, params=None):
        self.statements.append((statement, params))
        return _Result()

    def close(self):
        pass


def _database(monkeypatch):
    connection = _Connection()
    monkeypatch.setattr(database.psycopg, "connect", lambda *_args, **_kwargs: connection)
    return database.Database("postgresql://test"), connection


def test_flight_upsert_ignores_duplicate_or_out_of_order_observations(monkeypatch):
    db, connection = _database(monkeypatch)
    db.persist_flight(
        {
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
    )

    statement, values = connection.statements[-1]
    assert "ON CONFLICT (id) DO UPDATE" in statement
    assert "EXCLUDED.observed_at > flights.observed_at" in statement
    assert values[-1] == datetime.fromtimestamp(1_700_000_000, tz=UTC)


def test_weather_upsert_tracks_low_visibility_and_returns_current_count(monkeypatch):
    db, connection = _database(monkeypatch)
    assert (
        db.persist_weather(
            {
                "icao": "KJFK",
                "observed_at": 1_700_000_000,
                "visibility_sm": 2,
                "ceiling_ft": 1500,
                "wind_dir": 90,
                "wind_kts": 10,
                "category": "IFR",
                "raw": "simulated",
            }
        )
        == 2
    )

    statement, values = connection.statements[0]
    assert "ON CONFLICT (icao) DO UPDATE" in statement
    assert values[-1] is True
    assert (
        "SELECT count(*) FROM airport_weather WHERE low_visibility" in connection.statements[1][0]
    )
