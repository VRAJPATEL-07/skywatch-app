from datetime import UTC, datetime

import psycopg
import redis
from fastapi.testclient import TestClient

from skywatch_api.dependencies import get_database_connection, get_redis_client
from skywatch_api.main import app


class _Cursor:
    def __init__(self, rows):
        self._rows = rows

    def fetchall(self):
        return self._rows

    def fetchone(self):
        return self._rows[0] if self._rows else None


class _Database:
    def __init__(self, *, unavailable=False):
        self.unavailable = unavailable

    def execute(self, query, params=None):
        if self.unavailable:
            raise psycopg.OperationalError("database unavailable")
        if "FROM flights" in query:
            if "WHERE id" in query:
                if params == ("missing",):
                    return _Cursor([])
                return _Cursor([_flight()])
            return _Cursor([_flight()])
        if "FROM airports" in query:
            if params == ("KJFK",):
                return _Cursor([_airport_weather()])
            return _Cursor([])
        return _Cursor([(1,)])

    def close(self):
        pass


class _Redis:
    def __init__(self, *, unavailable=False):
        self.unavailable = unavailable

    def ping(self):
        if self.unavailable:
            raise redis.ConnectionError("redis unavailable")
        return True

    def close(self):
        pass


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
        "observed_at": datetime(2026, 11, 29, tzinfo=UTC),
        "is_stale": False,
    }


def _airport_weather():
    return {
        "icao": "KJFK",
        "name": "John F. Kennedy International",
        "lat": 40.6398,
        "lon": -73.7789,
        "weather_observed_at": datetime(2026, 11, 29, tzinfo=UTC),
        "visibility_sm": 2.0,
        "ceiling_ft": 1500,
        "wind_dir": 90,
        "wind_kts": 10,
        "category": "IFR",
        "raw": "KJFK SIMULATED",
        "low_visibility": True,
    }


def _client(database=None, redis_client=None):
    database = database or _Database()
    redis_client = redis_client or _Redis()

    def override_database():
        yield database

    def override_redis():
        yield redis_client

    app.dependency_overrides[get_database_connection] = override_database
    app.dependency_overrides[get_redis_client] = override_redis
    return TestClient(app)


def teardown_function():
    app.dependency_overrides.clear()


def test_health_and_status_endpoints():
    with _client() as client:
        assert client.get("/health").json() == {"status": "ok"}
        assert client.get("/status").json() == {
            "status": "ok",
            "database": "ok",
            "redis": "ok",
        }
        assert client.get("/ready").status_code == 200


def test_flights_list_and_detail():
    with _client() as client:
        response = client.get("/flights?limit=1")
        assert response.status_code == 200
        assert response.json()["count"] == 1
        assert response.json()["flights"][0]["id"] == "abc123"
        assert client.get("/flights/abc123").json()["dest"] == "KBOS"


def test_flights_limit_is_bounded():
    with _client() as client:
        assert client.get("/flights?limit=501").status_code == 422


def test_unknown_flight_and_airport_return_not_found():
    with _client() as client:
        assert client.get("/flights/missing").status_code == 404
        assert client.get("/airports/ZZZZ/briefing").status_code == 404


def test_airport_briefing_includes_weather_and_low_visibility_alert():
    with _client() as client:
        response = client.get("/airports/kjfk/briefing")

    assert response.status_code == 200
    assert response.json()["airport"]["icao"] == "KJFK"
    assert response.json()["weather"]["category"] == "IFR"
    assert response.json()["alerts"] == ["low_visibility"]


def test_readiness_reports_dependency_failure():
    with _client(database=_Database(unavailable=True)) as client:
        response = client.get("/ready")

    assert response.status_code == 503
    assert response.json()["database"] == "unavailable"
    assert response.json()["redis"] == "ok"


def test_metrics_endpoint_exposes_api_metrics():
    with _client() as client:
        client.get("/flights/abc123")
        client.get("/flights/def456")
        response = client.get("/metrics")

    assert response.status_code == 200
    assert "skywatch_api_requests_total" in response.text
    assert 'route="/flights/{flight_id}"' in response.text
    assert 'route="/flights/abc123"' not in response.text
