"""Redis service for readiness checks, idempotency caching, sliding-window rate limiting, and job queuing."""

from __future__ import annotations

from collections import defaultdict, deque
import logging
import time
from typing import Deque, Dict, Optional, Tuple

from fastapi import HTTPException, Request, status
import redis

from app.config import get_settings

logger = logging.getLogger(__name__)

_MEMORY_IDEM_CACHE: Dict[str, Tuple[str, float]] = {}
_MEMORY_RATE_WINDOWS: Dict[str, Deque[float]] = defaultdict(deque)
_MEMORY_REFRESH_JTIS: Dict[str, float] = {}
_REDIS_CLIENT: Optional[redis.Redis] = None

ARBITRATION_QUEUE_KEY = "factum:arbitration:queue"


def get_redis_client() -> redis.Redis:
    """Return a lazily initialized Redis client."""
    global _REDIS_CLIENT
    if _REDIS_CLIENT is None:
        settings = get_settings()
        _REDIS_CLIENT = redis.Redis.from_url(
            settings.REDIS_URL,
            decode_responses=True,
            socket_connect_timeout=1.0,
            socket_timeout=1.0,
        )
    return _REDIS_CLIENT


def reset_redis_client() -> None:
    """Reset cached Redis client (useful in tests)."""
    global _REDIS_CLIENT
    _REDIS_CLIENT = None


def ping_redis() -> bool:
    """Verify Redis connectivity with PING."""
    try:
        client = get_redis_client()
        return bool(client.ping())
    except Exception as exc:
        logger.debug("Redis PING failed: %s", type(exc).__name__)
        return False


def get_cached_idempotency(idem_key: str) -> Optional[str]:
    """Look up a previously processed dispute_id for an idempotency key."""
    cache_key = f"factum:idem:{idem_key}"
    try:
        val = get_redis_client().get(cache_key)
        if val:
            return str(val)
    except Exception:
        pass

    entry = _MEMORY_IDEM_CACHE.get(cache_key)
    if entry:
        dispute_id, expires_at = entry
        if time.time() < expires_at:
            return dispute_id
        _MEMORY_IDEM_CACHE.pop(cache_key, None)
    return None


def set_cached_idempotency(idem_key: str, dispute_id: str, ttl_seconds: int = 3600) -> None:
    """Cache an idempotency key -> dispute_id mapping."""
    cache_key = f"factum:idem:{idem_key}"
    try:
        get_redis_client().setex(cache_key, ttl_seconds, dispute_id)
    except Exception:
        _MEMORY_IDEM_CACHE[cache_key] = (dispute_id, time.time() + ttl_seconds)


def check_sliding_window_rate_limit(
    bucket_key: str,
    limit: int,
    window_seconds: int = 60,
) -> Tuple[bool, int]:
    """Sliding-window rate limiter backed by Redis sorted sets (with in-memory fallback).

    Returns (allowed, remaining).
    """
    now = time.time()
    window_start = now - window_seconds
    redis_key = f"factum:rl:{bucket_key}"

    try:
        client = get_redis_client()
        pipe = client.pipeline()
        pipe.zremrangebyscore(redis_key, 0, window_start)
        pipe.zcard(redis_key)
        pipe.zadd(redis_key, {f"{now}:{time.monotonic_ns()}": now})
        pipe.expire(redis_key, window_seconds + 5)
        _, current_count, _, _ = pipe.execute()
        if int(current_count) >= limit:
            return False, 0
        return True, max(0, limit - int(current_count) - 1)
    except Exception:
        dq = _MEMORY_RATE_WINDOWS[redis_key]
        while dq and dq[0] <= window_start:
            dq.popleft()
        if len(dq) >= limit:
            return False, 0
        dq.append(now)
        return True, max(0, limit - len(dq))


def enforce_rate_limit(request: Request, scope: str, limit: int, window_seconds: int = 60) -> None:
    """FastAPI helper that raises 429 Too Many Requests when sliding-window limit is exceeded."""
    client_ip = request.client.host if request.client else "unknown"
    allowed, _ = check_sliding_window_rate_limit(f"{scope}:{client_ip}", limit=limit, window_seconds=window_seconds)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded for {scope}. Try again shortly.",
        )


def enqueue_arbitration_job(dispute_id: str) -> bool:
    """Push a dispute_id onto the Redis arbitration queue when Kafka is disabled."""
    try:
        get_redis_client().lpush(ARBITRATION_QUEUE_KEY, dispute_id)
        return True
    except Exception as exc:
        logger.debug("Redis queue push failed: %s", type(exc).__name__)
        return False


def dequeue_arbitration_job() -> Optional[str]:
    """Pop the next dispute_id from the Redis arbitration queue (non-blocking)."""
    try:
        val = get_redis_client().rpop(ARBITRATION_QUEUE_KEY)
        return str(val) if val else None
    except Exception:
        return None


def store_refresh_jti(jti: str, ttl_seconds: int) -> None:
    """Register an active refresh token JTI for rotation and revocation."""
    key = f"factum:rt:{jti}"
    try:
        get_redis_client().setex(key, ttl_seconds, "1")
    except Exception:
        _MEMORY_REFRESH_JTIS[key] = time.time() + ttl_seconds


def is_refresh_jti_active(jti: str) -> bool:
    """Check whether a refresh token JTI is still active (not rotated or revoked)."""
    key = f"factum:rt:{jti}"
    try:
        return bool(get_redis_client().get(key))
    except Exception:
        exp = _MEMORY_REFRESH_JTIS.get(key)
        if exp is None:
            return False
        if time.time() >= exp:
            _MEMORY_REFRESH_JTIS.pop(key, None)
            return False
        return True


def revoke_refresh_jti(jti: str) -> None:
    """Revoke a refresh token JTI on rotation or logout."""
    key = f"factum:rt:{jti}"
    try:
        get_redis_client().delete(key)
    except Exception:
        pass
    _MEMORY_REFRESH_JTIS.pop(key, None)
