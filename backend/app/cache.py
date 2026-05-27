import json
from typing import Any

import redis.asyncio as aioredis

from app.config import REDIS_URL

_redis: aioredis.Redis | None = None


def get_redis() -> aioredis.Redis:
    global _redis
    if _redis is None:
        _redis = aioredis.from_url(REDIS_URL, decode_responses=True)
    return _redis


async def cache_get(key: str) -> Any | None:
    r = get_redis()
    raw = await r.get(key)
    if raw is None:
        return None
    return json.loads(raw)


async def cache_set(key: str, value: Any, ttl: int = 60) -> None:
    r = get_redis()
    await r.set(key, json.dumps(value), ex=ttl)


async def cache_delete(key: str) -> None:
    r = get_redis()
    await r.delete(key)


async def rate_limit_apply(email: str) -> bool:
    """Sliding-window: max 1 application per email per hour. Returns True if allowed."""
    r = get_redis()
    key = f"rate:apply:{email}"
    exists = await r.get(key)
    if exists:
        return False
    await r.set(key, "1", ex=3600)
    return True
