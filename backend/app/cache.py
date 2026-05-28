import json
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import redis.asyncio as aioredis

from app.config import REDIS_URL

_redis: aioredis.Redis | None = None

APPLY_COOLDOWN_SECONDS = 3600
MAGIC_LINK_TTL_SECONDS = 600
SESSION_TTL_SECONDS = 24 * 3600
STATS_TTL_SECONDS = 8 * 24 * 3600  # keep daily counters ~8 days for the rolling weekly view


def get_redis() -> aioredis.Redis:
    global _redis
    if _redis is None:
        _redis = aioredis.from_url(REDIS_URL, decode_responses=True)
    return _redis


# ── Cache-aside for the open-jobs list ────────────────────────────────────────


async def cache_get(key: str) -> Any | None:
    raw = await get_redis().get(key)
    return None if raw is None else json.loads(raw)


async def cache_set(key: str, value: Any, ttl: int = 60) -> None:
    await get_redis().set(key, json.dumps(value), ex=ttl)


async def cache_delete(key: str) -> None:
    await get_redis().delete(key)


# ── Per-job view counter (visible on UI) ──────────────────────────────────────


def _views_key(job_id: int) -> str:
    return f"job:views:{job_id}"


async def incr_job_views(job_id: int) -> int:
    return int(await get_redis().incr(_views_key(job_id)))


async def get_job_views_batch(job_ids: list[int]) -> dict[int, int]:
    if not job_ids:
        return {}
    keys = [_views_key(jid) for jid in job_ids]
    values = await get_redis().mget(*keys)
    return {jid: int(v) if v else 0 for jid, v in zip(job_ids, values)}


# ── Apply cooldown (sliding window rate limit, visible TTL) ───────────────────


def _rate_key(email: str) -> str:
    return f"rate:apply:{email.lower()}"


async def apply_cooldown_remaining(email: str) -> int:
    """Seconds remaining before the email may apply again. 0 if no cooldown."""
    ttl = int(await get_redis().ttl(_rate_key(email)))
    return ttl if ttl > 0 else 0


async def set_apply_cooldown(email: str) -> None:
    await get_redis().set(_rate_key(email), "1", ex=APPLY_COOLDOWN_SECONDS)


# ── Daily application stats (admin dashboard) ─────────────────────────────────


def _stats_key(day: str) -> str:
    return f"stats:applications:{day}"


def _today_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


async def incr_application_stats() -> None:
    key = _stats_key(_today_utc())
    pipe = get_redis().pipeline()
    pipe.incr(key)
    pipe.expire(key, STATS_TTL_SECONDS)
    await pipe.execute()


async def get_application_stats() -> dict[str, Any]:
    today_dt = datetime.now(timezone.utc).date()
    days = [(today_dt - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(7)]
    keys = [_stats_key(d) for d in days]
    values = await get_redis().mget(*keys)
    counts = [int(v) if v else 0 for v in values]
    by_day = [{"date": d, "count": c} for d, c in zip(days, counts)]
    return {
        "today": counts[0],
        "week": sum(counts),
        "last_7_days": list(reversed(by_day)),
    }


# ── Magic-link tokens (admin login) ───────────────────────────────────────────


def _magic_key(token: str) -> str:
    return f"auth:magic:{token}"


async def store_magic_link_token(email: str) -> str:
    token = secrets.token_urlsafe(32)
    await get_redis().set(_magic_key(token), email.lower(), ex=MAGIC_LINK_TTL_SECONDS)
    return token


async def consume_magic_link_token(token: str) -> str | None:
    """Atomic GET + DEL so a magic link only works once."""
    redis = get_redis()
    key = _magic_key(token)
    async with redis.pipeline(transaction=True) as pipe:
        pipe.get(key)
        pipe.delete(key)
        results = await pipe.execute()
    return results[0]


# ── Admin sessions ────────────────────────────────────────────────────────────


def _session_key(token: str) -> str:
    return f"auth:session:{token}"


async def create_session(email: str) -> str:
    token = secrets.token_urlsafe(32)
    await get_redis().set(_session_key(token), email.lower(), ex=SESSION_TTL_SECONDS)
    return token


async def lookup_session(token: str) -> str | None:
    return await get_redis().get(_session_key(token))


async def delete_session(token: str) -> None:
    await get_redis().delete(_session_key(token))
