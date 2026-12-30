# middleware/rate_limiter.py — Progressive rate limiting & tarpitting.
#
# Uses Redis for distributed rate limiting (shared across all workers/containers).
# Falls back to in-memory tracking if Redis is unavailable (local dev).
#
# Progressive response:
#   ≤60 req/min  → normal
#   61-120       → +200ms artificial delay (tarpit)
#   121-200      → +1s delay
#   >200         → HTTP 429 Too Many Requests
#
# Also provides per-endpoint rate limiting for sensitive operations.

import asyncio
import time
import logging
from collections import defaultdict

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

logger = logging.getLogger("trustguard.rate_limiter")

# ── Redis connection (lazy init) ──────────────────────────────────────────────

_redis_client = None
_redis_available = None


def _get_redis():
    """Lazily connect to Redis. Returns None if unavailable."""
    global _redis_client, _redis_available

    if _redis_available is False:
        return None

    if _redis_client is not None:
        return _redis_client

    try:
        import redis
        from app.config import settings

        _redis_client = redis.Redis.from_url(
            settings.REDIS_URL,
            decode_responses=True,
            socket_connect_timeout=2,
        )
        _redis_client.ping()
        _redis_available = True
        logger.info("✓ Rate limiter using Redis (distributed)")
        return _redis_client
    except Exception as e:
        logger.warning(f"⚠ Redis unavailable ({e}), using in-memory rate limiter")
        _redis_available = False
        return None


# ── Redis-backed sliding window ───────────────────────────────────────────────

class _RedisSlidingWindow:
    """Track request counts per key using Redis sorted sets (60-second window)."""

    def __init__(self, redis_client):
        self._redis = redis_client

    def record(self, key: str) -> int:
        """Record a request and return current count in the window."""
        now = time.time()
        rl_key = f"rl:{key}"

        pipe = self._redis.pipeline()
        pipe.zremrangebyscore(rl_key, 0, now - 60)  # Remove entries older than 60s
        pipe.zadd(rl_key, {f"{now}": now})           # Add current timestamp
        pipe.zcard(rl_key)                           # Count entries
        pipe.expire(rl_key, 120)                     # TTL as safety net
        results = pipe.execute()

        return results[2]  # zcard result

    def get_count(self, key: str) -> int:
        """Get current request count without recording."""
        now = time.time()
        rl_key = f"rl:{key}"
        self._redis.zremrangebyscore(rl_key, 0, now - 60)
        return self._redis.zcard(rl_key)


# ── In-memory fallback ────────────────────────────────────────────────────────

class _InMemorySlidingWindow:
    """Track request timestamps per key in a 60-second sliding window (fallback)."""

    def __init__(self):
        self._windows: dict[str, list[float]] = defaultdict(list)

    def record(self, key: str) -> int:
        now = time.time()
        window = self._windows[key]
        cutoff = now - 60
        self._windows[key] = [t for t in window if t > cutoff]
        self._windows[key].append(now)
        return len(self._windows[key])

    def get_count(self, key: str) -> int:
        now = time.time()
        cutoff = now - 60
        self._windows[key] = [t for t in self._windows[key] if t > cutoff]
        return len(self._windows[key])

    def cleanup(self):
        now = time.time()
        cutoff = now - 120
        stale = [k for k, v in self._windows.items() if not v or v[-1] < cutoff]
        for k in stale:
            del self._windows[k]


# ── Window factory ────────────────────────────────────────────────────────────

_window_instance = None
_fallback_window = _InMemorySlidingWindow()


def _get_window():
    """Get the appropriate sliding window implementation."""
    global _window_instance

    if _window_instance is not None:
        return _window_instance

    redis_client = _get_redis()
    if redis_client:
        _window_instance = _RedisSlidingWindow(redis_client)
    else:
        _window_instance = _fallback_window

    return _window_instance


# ── Sensitive endpoint rate limits ────────────────────────────────────────────

_SENSITIVE_ENDPOINTS = {
    "/api/v1/auth/login":    10,
    "/api/v1/webauthn/login/complete": 10,   # max 10 login attempts per minute
    "/api/v1/auth/register": 5,    # max 5 registrations per minute
    "/api/v1/mfa/verify":    10,   # max 10 MFA attempts per minute
    "/oauth/token":          20,   # max 20 token requests per minute
}

# ── Tarpit thresholds ─────────────────────────────────────────────────────────

_TARPIT_TIERS = [
    (200, None),      # >200 → block
    (120, 1.0),       # 121-200 → 1 second delay
    (60,  0.2),       # 61-120 → 200ms delay
]


class RateLimiterMiddleware(BaseHTTPMiddleware):
    """
    Progressive rate limiting middleware with tarpitting.

    - Adds X-RateLimit-* headers to every response
    - Progressively slows down high-rate requesters
    - Blocks excessive requesters with 429
    - Uses Redis for distributed enforcement (falls back to in-memory)
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        # Extract client IP
        client_ip = request.client.host if request.client else "unknown"
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            client_ip = forwarded.split(",")[0].strip()

        path = request.url.path
        window = _get_window()

        # ── Per-endpoint limits for sensitive routes ──────────────────────
        endpoint_limit = _SENSITIVE_ENDPOINTS.get(path)
        if endpoint_limit:
            ep_key = f"{client_ip}:{path}"
            ep_count = window.record(ep_key)
            if ep_count > endpoint_limit:
                logger.warning(f"Endpoint rate limit exceeded: {client_ip} → {path} ({ep_count}/{endpoint_limit})")
                return JSONResponse(
                    status_code=429,
                    content={
                        "detail": "Rate limit exceeded for this endpoint",
                        "retry_after": 60,
                    },
                    headers={
                        "Retry-After": "60",
                        "X-RateLimit-Limit": str(endpoint_limit),
                        "X-RateLimit-Remaining": "0",
                    },
                )

        # ── Global per-IP rate limiting ───────────────────────────────────
        count = window.record(client_ip)

        # Determine tarpit delay
        delay = 0.0
        for threshold, tarpit_delay in _TARPIT_TIERS:
            if count > threshold:
                if tarpit_delay is None:
                    # Block
                    logger.warning(f"IP blocked: {client_ip} ({count} req/min)")
                    return JSONResponse(
                        status_code=429,
                        content={
                            "detail": "Too many requests — you have been rate limited",
                            "retry_after": 60,
                            "requests_per_minute": count,
                        },
                        headers={
                            "Retry-After": "60",
                            "X-RateLimit-Limit": "200",
                            "X-RateLimit-Remaining": "0",
                        },
                    )
                delay = tarpit_delay
                break

        # Apply tarpit delay
        if delay > 0:
            logger.info(f"Tarpitting {client_ip}: +{delay}s delay ({count} req/min)")
            await asyncio.sleep(delay)

        # Process the request
        response = await call_next(request)

        # Add rate limit headers
        remaining = max(0, 200 - count)
        response.headers["X-RateLimit-Limit"] = "200"
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        response.headers["X-RateLimit-Reset"] = str(int(time.time()) + 60)

        if delay > 0:
            response.headers["X-RateLimit-Tarpit"] = f"{delay}s"

        return response
