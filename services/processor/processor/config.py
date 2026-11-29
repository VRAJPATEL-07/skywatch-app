"""Runtime configuration for the stream processor."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    redis_url: str = "redis://localhost:6379/0"
    stream_name: str = "skywatch:events"
    consumer_group: str = "skywatch-processors"
    consumer_name: str = "processor-1"
    database_url: str = ""
    metrics_port: int = 8002
    batch_size: int = 100
    block_ms: int = 1000
    claim_idle_ms: int = 60_000
    stale_after_seconds: int = 60

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        env = os.environ if env is None else env
        settings = cls(
            redis_url=env.get("REDIS_URL", cls.redis_url),
            stream_name=env.get("STREAM_NAME", cls.stream_name),
            consumer_group=env.get("CONSUMER_GROUP", cls.consumer_group),
            consumer_name=env.get("CONSUMER_NAME", cls.consumer_name),
            database_url=env.get("DATABASE_URL", cls.database_url),
            metrics_port=int(env.get("METRICS_PORT", cls.metrics_port)),
            batch_size=int(env.get("BATCH_SIZE", cls.batch_size)),
            block_ms=int(env.get("BLOCK_MS", cls.block_ms)),
            claim_idle_ms=int(env.get("CLAIM_IDLE_MS", cls.claim_idle_ms)),
            stale_after_seconds=int(env.get("STALE_AFTER_SECONDS", cls.stale_after_seconds)),
        )
        if not settings.database_url:
            raise ValueError("DATABASE_URL must be set")
        if not settings.stream_name or not settings.consumer_group or not settings.consumer_name:
            raise ValueError("STREAM_NAME, CONSUMER_GROUP, and CONSUMER_NAME must not be empty")
        if settings.metrics_port < 1 or settings.metrics_port > 65535:
            raise ValueError("METRICS_PORT must be between 1 and 65535")
        if settings.batch_size < 1:
            raise ValueError("BATCH_SIZE must be at least 1")
        if settings.block_ms < 0 or settings.claim_idle_ms < 0:
            raise ValueError("BLOCK_MS and CLAIM_IDLE_MS must not be negative")
        if settings.stale_after_seconds < 1:
            raise ValueError("STALE_AFTER_SECONDS must be at least 1")
        return settings
