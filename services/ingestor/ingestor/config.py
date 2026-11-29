"""Runtime configuration, read from environment variables."""
from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass

VALID_MODES = ("simulator", "live")


@dataclass(frozen=True)
class Settings:
    mode: str = "simulator"
    redis_url: str = "redis://localhost:6379/0"
    stream_name: str = "skywatch:events"
    stream_maxlen: int = 10_000
    sim_flights: int = 25
    sim_seed: int | None = None
    # Simulated aircraft move faster than real time so the map visibly changes.
    sim_time_scale: float = 60.0
    flight_interval_sec: float = 5.0
    weather_interval_sec: float = 60.0
    metrics_port: int = 8001
    log_level: str = "INFO"

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        env = os.environ if env is None else env
        seed = env.get("SIM_SEED")
        settings = cls(
            mode=env.get("MODE", cls.mode).lower(),
            redis_url=env.get("REDIS_URL", cls.redis_url),
            stream_name=env.get("STREAM_NAME", cls.stream_name),
            stream_maxlen=int(env.get("STREAM_MAXLEN", cls.stream_maxlen)),
            sim_flights=int(env.get("SIM_FLIGHTS", cls.sim_flights)),
            sim_seed=int(seed) if seed else None,
            sim_time_scale=float(env.get("SIM_TIME_SCALE", cls.sim_time_scale)),
            flight_interval_sec=float(
                env.get("FLIGHT_INTERVAL_SEC", cls.flight_interval_sec)
            ),
            weather_interval_sec=float(
                env.get("WEATHER_INTERVAL_SEC", cls.weather_interval_sec)
            ),
            metrics_port=int(env.get("METRICS_PORT", cls.metrics_port)),
            log_level=env.get("LOG_LEVEL", cls.log_level).upper(),
        )
        if settings.mode not in VALID_MODES:
            raise ValueError(f"MODE must be one of {VALID_MODES}, got {settings.mode!r}")
        if settings.sim_flights < 1:
            raise ValueError("SIM_FLIGHTS must be at least 1")
        return settings
