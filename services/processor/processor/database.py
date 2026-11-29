"""PostgreSQL schema and idempotent event persistence."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
from ingestor.airports import AIRPORTS


class Database:
    def __init__(self, database_url: str) -> None:
        self._database_url = database_url
        self._connection = self._connect()

    def _connect(self) -> psycopg.Connection:
        return psycopg.connect(self._database_url, autocommit=True)

    def reconnect(self) -> None:
        self._connection.close()
        self._connection = self._connect()

    def initialize(self) -> None:
        statements = (
            """
            CREATE TABLE IF NOT EXISTS airports (
                icao TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                latitude DOUBLE PRECISION NOT NULL,
                longitude DOUBLE PRECISION NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS flights (
                id TEXT PRIMARY KEY,
                callsign TEXT NOT NULL,
                latitude DOUBLE PRECISION NOT NULL,
                longitude DOUBLE PRECISION NOT NULL,
                altitude_ft INTEGER NOT NULL,
                speed_kts DOUBLE PRECISION NOT NULL,
                heading DOUBLE PRECISION NOT NULL,
                origin TEXT NOT NULL,
                destination TEXT NOT NULL,
                observed_at TIMESTAMPTZ NOT NULL,
                is_stale BOOLEAN NOT NULL DEFAULT FALSE
            )
            """,
            """
            CREATE INDEX IF NOT EXISTS flights_observed_at_idx
                ON flights (observed_at)
            """,
            """
            CREATE TABLE IF NOT EXISTS airport_weather (
                icao TEXT PRIMARY KEY REFERENCES airports (icao),
                observed_at TIMESTAMPTZ NOT NULL,
                visibility_sm DOUBLE PRECISION NOT NULL,
                ceiling_ft INTEGER,
                wind_dir INTEGER NOT NULL,
                wind_kts INTEGER NOT NULL,
                category TEXT NOT NULL,
                raw TEXT NOT NULL,
                low_visibility BOOLEAN NOT NULL
            )
            """,
        )
        with self._connection.transaction():
            for statement in statements:
                self._connection.execute(statement)
            for airport in AIRPORTS:
                self._connection.execute(
                    """
                    INSERT INTO airports (icao, name, latitude, longitude)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (icao) DO UPDATE SET
                        name = EXCLUDED.name,
                        latitude = EXCLUDED.latitude,
                        longitude = EXCLUDED.longitude
                    """,
                    (airport.icao, airport.name, airport.lat, airport.lon),
                )

    def persist_flight(self, data: dict[str, Any]) -> None:
        observed_at = _as_datetime(data["observed_at"])
        with self._connection.transaction():
            self._connection.execute(
                """
                INSERT INTO flights (
                    id, callsign, latitude, longitude, altitude_ft, speed_kts,
                    heading, origin, destination, observed_at, is_stale
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, FALSE)
                ON CONFLICT (id) DO UPDATE SET
                    callsign = EXCLUDED.callsign,
                    latitude = EXCLUDED.latitude,
                    longitude = EXCLUDED.longitude,
                    altitude_ft = EXCLUDED.altitude_ft,
                    speed_kts = EXCLUDED.speed_kts,
                    heading = EXCLUDED.heading,
                    origin = EXCLUDED.origin,
                    destination = EXCLUDED.destination,
                    observed_at = EXCLUDED.observed_at,
                    is_stale = FALSE
                WHERE EXCLUDED.observed_at > flights.observed_at
                """,
                (
                    data["id"],
                    data["callsign"],
                    data["lat"],
                    data["lon"],
                    data["altitude_ft"],
                    data["speed_kts"],
                    data["heading"],
                    data["origin"],
                    data["dest"],
                    observed_at,
                ),
            )

    def persist_weather(self, data: dict[str, Any]) -> int:
        observed_at = _as_datetime(data["observed_at"])
        low_visibility = data["visibility_sm"] < 3
        with self._connection.transaction():
            self._connection.execute(
                """
                INSERT INTO airport_weather (
                    icao, observed_at, visibility_sm, ceiling_ft, wind_dir,
                    wind_kts, category, raw, low_visibility
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (icao) DO UPDATE SET
                    observed_at = EXCLUDED.observed_at,
                    visibility_sm = EXCLUDED.visibility_sm,
                    ceiling_ft = EXCLUDED.ceiling_ft,
                    wind_dir = EXCLUDED.wind_dir,
                    wind_kts = EXCLUDED.wind_kts,
                    category = EXCLUDED.category,
                    raw = EXCLUDED.raw,
                    low_visibility = EXCLUDED.low_visibility
                WHERE EXCLUDED.observed_at > airport_weather.observed_at
                """,
                (
                    data["icao"],
                    observed_at,
                    data["visibility_sm"],
                    data["ceiling_ft"],
                    data["wind_dir"],
                    data["wind_kts"],
                    data["category"],
                    data["raw"],
                    low_visibility,
                ),
            )
            row = self._connection.execute(
                "SELECT count(*) FROM airport_weather WHERE low_visibility"
            ).fetchone()
        return int(row[0])

    def update_stale_flights(self, stale_after_seconds: int) -> int:
        cutoff = datetime.now(UTC) - timedelta(seconds=stale_after_seconds)
        with self._connection.transaction():
            self._connection.execute(
                """
                UPDATE flights
                SET is_stale = observed_at < %s
                WHERE is_stale IS DISTINCT FROM (observed_at < %s)
                """,
                (cutoff, cutoff),
            )
            row = self._connection.execute("SELECT count(*) FROM flights WHERE is_stale").fetchone()
        return int(row[0])

    def close(self) -> None:
        self._connection.close()


def _as_datetime(epoch_seconds: float) -> datetime:
    return datetime.fromtimestamp(epoch_seconds, tz=UTC)
