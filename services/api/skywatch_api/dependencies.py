"""External service dependencies used by API routes."""

from __future__ import annotations

from collections.abc import Iterator

import psycopg
import redis
from psycopg.rows import dict_row

from .config import get_settings


def get_database_connection() -> Iterator[psycopg.Connection]:
    connection = psycopg.connect(
        get_settings().database_url,
        autocommit=True,
        connect_timeout=3,
        row_factory=dict_row,
    )
    try:
        yield connection
    finally:
        connection.close()


def get_redis_client() -> Iterator[redis.Redis]:
    client = redis.Redis.from_url(
        get_settings().redis_url,
        decode_responses=True,
        socket_timeout=2,
        socket_connect_timeout=2,
    )
    try:
        yield client
    finally:
        client.close()
