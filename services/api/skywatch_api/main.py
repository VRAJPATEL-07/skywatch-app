"""SkyWatch flight and airport briefing API."""

from __future__ import annotations

import logging
import time
from typing import Annotated, Any

import psycopg
import redis
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

from .dependencies import get_database_connection, get_redis_client
from .models import AirportBriefing, FlightList, FlightRecord

log = logging.getLogger("skywatch_api")

DatabaseConnection = Annotated[psycopg.Connection, Depends(get_database_connection)]
RedisClient = Annotated[redis.Redis, Depends(get_redis_client)]

REQUESTS = Counter(
    "skywatch_api_requests_total",
    "HTTP requests handled by the SkyWatch API.",
    ["method", "route", "status"],
)
REQUEST_DURATION = Histogram(
    "skywatch_api_request_duration_seconds",
    "HTTP request duration in seconds.",
    ["method", "route"],
)

app = FastAPI(title="SkyWatch API", version="0.1.0")


@app.middleware("http")
async def record_request_metrics(request: Request, call_next: Any) -> Response:
    started_at = time.perf_counter()
    response = await call_next(request)
    route = request.scope.get("route")
    route_path = getattr(route, "path", "unmatched")
    REQUEST_DURATION.labels(request.method, route_path).observe(time.perf_counter() - started_at)
    REQUESTS.labels(request.method, route_path, str(response.status_code)).inc()
    return response


@app.exception_handler(psycopg.Error)
async def handle_database_error(_request: Request, exc: psycopg.Error) -> JSONResponse:
    log.exception("database operation failed", exc_info=exc)
    return JSONResponse(status_code=503, content={"detail": "Database unavailable"})


@app.exception_handler(redis.RedisError)
async def handle_redis_error(_request: Request, exc: redis.RedisError) -> JSONResponse:
    log.exception("Redis operation failed", exc_info=exc)
    return JSONResponse(status_code=503, content={"detail": "Redis unavailable"})


@app.get("/flights", response_model=FlightList)
def list_flights(
    connection: DatabaseConnection,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> dict[str, Any]:
    rows = connection.execute(
        """
        SELECT id, callsign, latitude AS lat, longitude AS lon, altitude_ft,
               speed_kts, heading, origin, destination AS dest, observed_at, is_stale
        FROM flights
        ORDER BY observed_at DESC, id
        LIMIT %s
        """,
        (limit,),
    ).fetchall()
    return {"count": len(rows), "flights": rows}


@app.get("/flights/{flight_id}", response_model=FlightRecord)
def get_flight(
    flight_id: str,
    connection: DatabaseConnection,
) -> dict[str, Any]:
    row = connection.execute(
        """
        SELECT id, callsign, latitude AS lat, longitude AS lon, altitude_ft,
               speed_kts, heading, origin, destination AS dest, observed_at, is_stale
        FROM flights
        WHERE id = %s
        """,
        (flight_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Flight not found")
    return row


@app.get("/airports/{icao}/briefing", response_model=AirportBriefing)
def airport_briefing(
    icao: str,
    connection: DatabaseConnection,
) -> dict[str, Any]:
    row = connection.execute(
        """
        SELECT a.icao, a.name, a.latitude AS lat, a.longitude AS lon,
               w.observed_at AS weather_observed_at, w.visibility_sm, w.ceiling_ft,
               w.wind_dir, w.wind_kts, w.category, w.raw, w.low_visibility
        FROM airports AS a
        LEFT JOIN airport_weather AS w ON w.icao = a.icao
        WHERE a.icao = %s
        """,
        (icao.upper(),),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Airport not found")

    weather = None
    alerts: list[str] = []
    if row["weather_observed_at"] is not None:
        weather = {
            "observed_at": row["weather_observed_at"],
            "visibility_sm": row["visibility_sm"],
            "ceiling_ft": row["ceiling_ft"],
            "wind_dir": row["wind_dir"],
            "wind_kts": row["wind_kts"],
            "category": row["category"],
            "raw": row["raw"],
            "low_visibility": row["low_visibility"],
        }
        if row["low_visibility"]:
            alerts.append("low_visibility")

    return {
        "airport": {
            "icao": row["icao"],
            "name": row["name"],
            "lat": row["lat"],
            "lon": row["lon"],
        },
        "weather": weather,
        "alerts": alerts,
    }


def _dependency_status(
    connection: psycopg.Connection,
    client: redis.Redis,
) -> dict[str, str]:
    database_status = "ok"
    redis_status = "ok"
    try:
        connection.execute("SELECT 1 FROM airports LIMIT 0")
        connection.execute("SELECT 1 FROM flights LIMIT 0")
        connection.execute("SELECT 1 FROM airport_weather LIMIT 0")
    except psycopg.Error:
        database_status = "unavailable"
    try:
        client.ping()
    except redis.RedisError:
        redis_status = "unavailable"
    return {
        "status": "ok" if database_status == "ok" and redis_status == "ok" else "degraded",
        "database": database_status,
        "redis": redis_status,
    }


@app.get("/status")
def status(
    connection: DatabaseConnection,
    client: RedisClient,
) -> dict[str, str]:
    return _dependency_status(connection, client)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/ready")
def ready(
    connection: DatabaseConnection,
    client: RedisClient,
) -> JSONResponse:
    dependency_status = _dependency_status(connection, client)
    status_code = 200 if dependency_status["status"] == "ok" else 503
    return JSONResponse(status_code=status_code, content=dependency_status)


@app.get("/metrics", include_in_schema=False)
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
