"""Validation and decoding for ingestor stream events."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class StreamEvent:
    kind: str
    data: dict[str, Any]


def decode_event(fields: dict[str, str]) -> StreamEvent:
    try:
        kind = fields["type"]
        data = json.loads(fields["data"])
    except (KeyError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid stream entry fields: {exc}") from exc
    if kind not in ("flight", "weather") or not isinstance(data, dict):
        raise ValueError("stream entry must contain a flight or weather object")
    if kind == "flight":
        _validate_flight(data)
    else:
        _validate_weather(data)
    return StreamEvent(kind=kind, data=data)


def _require_string(data: dict[str, Any], key: str) -> None:
    if not isinstance(data.get(key), str) or not data[key]:
        raise ValueError(f"{key} must be a non-empty string")


def _require_number(data: dict[str, Any], key: str) -> None:
    value = data.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{key} must be a number")
    if not math.isfinite(value):
        raise ValueError(f"{key} must be finite")


def _validate_flight(data: dict[str, Any]) -> None:
    for key in ("id", "callsign", "origin", "dest"):
        _require_string(data, key)
    for key in ("lat", "lon", "altitude_ft", "speed_kts", "heading", "observed_at"):
        _require_number(data, key)
    if not -90 <= data["lat"] <= 90 or not -180 <= data["lon"] <= 180:
        raise ValueError("flight coordinates are out of range")


def _validate_weather(data: dict[str, Any]) -> None:
    _require_string(data, "icao")
    _require_string(data, "category")
    _require_string(data, "raw")
    for key in ("observed_at", "visibility_sm", "wind_dir", "wind_kts"):
        _require_number(data, key)
    if data.get("ceiling_ft") is not None:
        _require_number(data, "ceiling_ft")
