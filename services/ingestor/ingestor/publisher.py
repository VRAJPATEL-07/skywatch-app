"""Writes records to the Redis stream the processor reads from."""
from __future__ import annotations

import json
from typing import Any

import redis

from .metrics import RECORDS_PUBLISHED


class StreamPublisher:
    """Each stream entry has two fields:

    type  "flight" or "weather"
    data  the record as compact JSON
    """

    def __init__(
        self,
        client: redis.Redis,
        stream: str,
        maxlen: int = 10_000,
        approximate: bool = True,
    ) -> None:
        self._client = client
        self._stream = stream
        self._maxlen = maxlen
        self._approximate = approximate

    def publish(self, kind: str, records: list[dict[str, Any]]) -> int:
        if not records:
            return 0
        pipe = self._client.pipeline(transaction=False)
        for record in records:
            pipe.xadd(
                self._stream,
                {"type": kind, "data": json.dumps(record, separators=(",", ":"))},
                maxlen=self._maxlen,
                approximate=self._approximate,
            )
        pipe.execute()
        RECORDS_PUBLISHED.labels(type=kind).inc(len(records))
        return len(records)
