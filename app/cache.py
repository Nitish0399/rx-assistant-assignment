from __future__ import annotations

import json
from typing import Any, Optional

import redis

from .config import get_settings


_settings = get_settings()
_redis_client: Optional[redis.Redis] = None


def get_redis() -> redis.Redis:
    global _redis_client
    if _redis_client is None:
        _redis_client = redis.Redis.from_url(_settings.redis_url, decode_responses=True)
    return _redis_client


def cache_set(key: str, value: Any, ttl_seconds: Optional[int] = None) -> None:
    client = get_redis()
    payload = json.dumps(value)
    ttl = ttl_seconds or _settings.redis_cache_ttl_seconds
    client.setex(key, ttl, payload)


def cache_get(key: str) -> Any | None:
    client = get_redis()
    raw = client.get(key)
    if raw is None:
        return None
    return json.loads(raw)

