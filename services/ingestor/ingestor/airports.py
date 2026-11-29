"""A small fixed set of airports used by the simulator."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Airport:
    icao: str
    name: str
    lat: float
    lon: float


AIRPORTS: tuple[Airport, ...] = (
    Airport("KJFK", "New York John F. Kennedy Intl", 40.6398, -73.7789),
    Airport("KBOS", "Boston Logan Intl", 42.3643, -71.0052),
    Airport("KORD", "Chicago O'Hare Intl", 41.9786, -87.9048),
    Airport("KATL", "Atlanta Hartsfield-Jackson Intl", 33.6367, -84.4281),
    Airport("KDFW", "Dallas/Fort Worth Intl", 32.8998, -97.0403),
    Airport("KDEN", "Denver Intl", 39.8561, -104.6737),
    Airport("KLAX", "Los Angeles Intl", 33.9425, -118.4081),
    Airport("KSFO", "San Francisco Intl", 37.6190, -122.3750),
    Airport("KSEA", "Seattle-Tacoma Intl", 47.4502, -122.3088),
    Airport("KMIA", "Miami Intl", 25.7959, -80.2870),
)
