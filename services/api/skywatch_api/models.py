"""Typed API response models."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class FlightRecord(BaseModel):
    id: str
    callsign: str
    lat: float
    lon: float
    altitude_ft: int
    speed_kts: float
    heading: float
    origin: str
    dest: str
    observed_at: datetime
    is_stale: bool


class FlightList(BaseModel):
    count: int
    flights: list[FlightRecord]


class AirportRecord(BaseModel):
    icao: str
    name: str
    lat: float
    lon: float


class WeatherRecord(BaseModel):
    observed_at: datetime
    visibility_sm: float
    ceiling_ft: int | None
    wind_dir: int
    wind_kts: int
    category: str
    raw: str
    low_visibility: bool


class AirportBriefing(BaseModel):
    airport: AirportRecord
    weather: WeatherRecord | None
    alerts: list[str]
