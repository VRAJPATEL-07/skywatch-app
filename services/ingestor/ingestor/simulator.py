"""Fake flights and fake airport weather, so the demo never needs an outside API.

Everything here is synthetic. Callsigns use made-up prefixes on purpose so the
data can never be mistaken for real flights.
"""
from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass
from typing import Any

from .airports import AIRPORTS, Airport

EARTH_RADIUS_KM = 6371.0
KM_PER_NM = 1.852
CALLSIGN_PREFIXES = ("SKY", "SIM", "AER", "CLD")
CLIMB_DESCENT_FRACTION = 0.15  # first/last 15% of a route are climb/descent


# --------------------------------------------------------------------------
# Geometry helpers
# --------------------------------------------------------------------------
def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = phi2 - phi1
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlmb / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))


def initial_bearing(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compass bearing (0-360) from point 1 toward point 2."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dlmb = math.radians(lon2 - lon1)
    y = math.sin(dlmb) * math.cos(phi2)
    x = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(dlmb)
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


def intermediate_point(
    lat1: float, lon1: float, lat2: float, lon2: float, fraction: float
) -> tuple[float, float]:
    """Point `fraction` (0-1) of the way along the great circle from 1 to 2."""
    phi1, lmb1 = math.radians(lat1), math.radians(lon1)
    phi2, lmb2 = math.radians(lat2), math.radians(lon2)
    delta = haversine_km(lat1, lon1, lat2, lon2) / EARTH_RADIUS_KM
    if delta == 0:
        return lat1, lon1
    a = math.sin((1 - fraction) * delta) / math.sin(delta)
    b = math.sin(fraction * delta) / math.sin(delta)
    x = a * math.cos(phi1) * math.cos(lmb1) + b * math.cos(phi2) * math.cos(lmb2)
    y = a * math.cos(phi1) * math.sin(lmb1) + b * math.cos(phi2) * math.sin(lmb2)
    z = a * math.sin(phi1) + b * math.sin(phi2)
    return (
        math.degrees(math.atan2(z, math.hypot(x, y))),
        math.degrees(math.atan2(y, x)),
    )


# --------------------------------------------------------------------------
# Flights
# --------------------------------------------------------------------------
@dataclass
class _Aircraft:
    id: str  # looks like an ICAO24 hex address; stays the same across legs
    callsign: str
    origin: Airport
    dest: Airport
    distance_km: float
    traveled_km: float
    cruise_speed_kts: float
    cruise_alt_ft: int


class FlightSimulator:
    """Aircraft flying great-circle legs between a handful of airports."""

    def __init__(
        self,
        count: int = 25,
        seed: int | None = None,
        time_scale: float = 60.0,
        airports: tuple[Airport, ...] = AIRPORTS,
    ) -> None:
        if len(airports) < 2:
            raise ValueError("need at least two airports")
        self._rng = random.Random(seed)
        self._airports = airports
        self._time_scale = time_scale
        self._aircraft: list[_Aircraft] = []
        used_ids: set[str] = set()
        for _ in range(count):
            ac_id = f"{self._rng.getrandbits(24):06x}"
            while ac_id in used_ids:
                ac_id = f"{self._rng.getrandbits(24):06x}"
            used_ids.add(ac_id)
            ac = self._new_leg(ac_id, origin=self._rng.choice(airports))
            ac.traveled_km = self._rng.uniform(0, ac.distance_km)  # spread along routes
            self._aircraft.append(ac)

    def _new_leg(self, ac_id: str, origin: Airport) -> _Aircraft:
        dest = self._rng.choice([a for a in self._airports if a.icao != origin.icao])
        return _Aircraft(
            id=ac_id,
            callsign=f"{self._rng.choice(CALLSIGN_PREFIXES)}{self._rng.randint(100, 999)}",
            origin=origin,
            dest=dest,
            distance_km=haversine_km(origin.lat, origin.lon, dest.lat, dest.lon),
            traveled_km=0.0,
            cruise_speed_kts=self._rng.uniform(420, 480),
            cruise_alt_ft=self._rng.choice([31000, 33000, 35000, 37000, 39000]),
        )

    def tick(self, dt_seconds: float, now: float) -> list[dict[str, Any]]:
        """Advance by `dt_seconds` of real time and return one record per aircraft."""
        records = []
        for i, ac in enumerate(self._aircraft):
            sim_hours = dt_seconds * self._time_scale / 3600.0
            ac.traveled_km += ac.cruise_speed_kts * KM_PER_NM * sim_hours
            if ac.traveled_km >= ac.distance_km:  # landed: pick a new route
                ac = self._aircraft[i] = self._new_leg(ac.id, origin=ac.dest)
            records.append(self._record(ac, now))
        return records

    @staticmethod
    def _record(ac: _Aircraft, now: float) -> dict[str, Any]:
        progress = min(1.0, ac.traveled_km / ac.distance_km)
        lat, lon = intermediate_point(
            ac.origin.lat, ac.origin.lon, ac.dest.lat, ac.dest.lon, progress
        )
        # 1.0 at cruise, tapering toward the ends of the route.
        profile = max(0.03, min(1.0, progress / CLIMB_DESCENT_FRACTION,
                                (1 - progress) / CLIMB_DESCENT_FRACTION))
        return {
            "id": ac.id,
            "callsign": ac.callsign,
            "lat": round(lat, 5),
            "lon": round(lon, 5),
            "altitude_ft": int(round(ac.cruise_alt_ft * profile, -2)),
            "speed_kts": round(ac.cruise_speed_kts * (0.6 + 0.4 * profile)),
            "heading": round(initial_bearing(lat, lon, ac.dest.lat, ac.dest.lon), 1),
            "origin": ac.origin.icao,
            "dest": ac.dest.icao,
            "observed_at": now,
        }


# --------------------------------------------------------------------------
# Weather
# --------------------------------------------------------------------------
def flight_category(visibility_sm: float, ceiling_ft: int | None) -> str:
    """FAA flight category. `ceiling_ft=None` means no ceiling (clear skies)."""
    ceiling = math.inf if ceiling_ft is None else ceiling_ft
    if ceiling < 500 or visibility_sm < 1:
        return "LIFR"
    if ceiling < 1000 or visibility_sm < 3:
        return "IFR"
    if ceiling <= 3000 or visibility_sm <= 5:
        return "MVFR"
    return "VFR"


# category -> (visibility choices in SM, ceiling choices in ft)
_WEATHER_PROFILES: dict[str, tuple[list[float], list[int | None]]] = {
    "VFR": ([10, 10, 10, 9, 8, 7, 6], [None, None, 4500, 6000, 8000]),
    "MVFR": ([3, 4, 5], [1500, 2000, 2500, 3000]),
    "IFR": ([1, 2], [600, 700, 800, 900]),
    "LIFR": ([0.25, 0.5, 0.75], [100, 200, 300, 400]),
}
_BAD_WEATHER = ("MVFR", "IFR", "IFR", "LIFR")  # IFR twice: more common than LIFR


class WeatherSimulator:
    """Mostly clear weather with occasional multi-observation bad-weather episodes."""

    def __init__(
        self,
        seed: int | None = None,
        airports: tuple[Airport, ...] = AIRPORTS,
        episode_chance: float = 0.08,
    ) -> None:
        self._rng = random.Random(seed)
        self._airports = airports
        self._episode_chance = episode_chance
        # icao -> (category, observations remaining)
        self._episodes: dict[str, tuple[str, int]] = {}

    def observe(self, now: float) -> list[dict[str, Any]]:
        return [self._observe_airport(a, now) for a in self._airports]

    def _observe_airport(self, airport: Airport, now: float) -> dict[str, Any]:
        category, remaining = self._episodes.get(airport.icao, ("VFR", 0))
        if remaining > 0:
            self._episodes[airport.icao] = (category, remaining - 1)
        elif self._rng.random() < self._episode_chance:
            category = self._rng.choice(_BAD_WEATHER)
            self._episodes[airport.icao] = (category, self._rng.randint(3, 8))
        else:
            category = "VFR"

        vis_choices, ceil_choices = _WEATHER_PROFILES[category]
        visibility = self._rng.choice(vis_choices)
        ceiling = self._rng.choice(ceil_choices)
        wind_dir = self._rng.randrange(0, 360, 10)
        wind_kts = self._rng.randint(0, 25)
        return {
            "icao": airport.icao,
            "observed_at": now,
            "visibility_sm": visibility,
            "ceiling_ft": ceiling,
            "wind_dir": wind_dir,
            "wind_kts": wind_kts,
            "category": flight_category(visibility, ceiling),
            "raw": _fake_metar(airport.icao, now, wind_dir, wind_kts, visibility, ceiling),
        }


def _fake_metar(
    icao: str, now: float, wind_dir: int, wind_kts: int, visibility: float, ceiling: int | None
) -> str:
    stamp = _utc_ddhhmm(now)
    if ceiling is None:
        sky = "CLR"
    else:
        sky = f"{'OVC' if ceiling < 500 else 'BKN'}{ceiling // 100:03d}"
    return f"{icao} {stamp}Z {wind_dir:03d}{wind_kts:02d}KT {visibility:g}SM {sky} SIMULATED"


def _utc_ddhhmm(epoch: float) -> str:
    t = time.gmtime(epoch)
    return f"{t.tm_mday:02d}{t.tm_hour:02d}{t.tm_min:02d}"
