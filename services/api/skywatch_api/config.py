"""API configuration loaded from environment variables."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class Settings:
    database_url: str = ""
    redis_url: str = "redis://localhost:6379/0"
    stale_after_seconds: int = 60

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        env = os.environ if env is None else env
        settings = cls(
            database_url=env.get("DATABASE_URL", cls.database_url),
            redis_url=env.get("REDIS_URL", cls.redis_url),
            stale_after_seconds=int(env.get("STALE_AFTER_SECONDS", cls.stale_after_seconds)),
        )
        if not settings.database_url:
            raise ValueError("DATABASE_URL must be set")
        if settings.stale_after_seconds < 1:
            raise ValueError("STALE_AFTER_SECONDS must be at least 1")
        return settings


@lru_cache
def get_settings() -> Settings:
    return Settings.from_env()
