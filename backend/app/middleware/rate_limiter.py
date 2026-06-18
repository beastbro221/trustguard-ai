# middleware/rate_limiter.py — Progressive rate limiting & tarpitting.
#
# Tracks requests per IP per minute using sliding windows.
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

# ── Sliding window tracker ────────────────────────────────────────────────────

class _SlidingWindow:
    """Track request timestamps per IP in a 60-second sliding window."""

    def __init__(self):
        self._windows: dict[str, list[float]] = defaultdict(list)

    def record(self, key: str) -> int:
        """Record a request and return current count in the window."""
        now = time.time()
        window = self._windows[key]

        # Purge entries older than 60 seconds
        cutoff = now - 60
        self._windows[key] = [t for t in window if t > cutoff]
        self._windows[key].append(now)

        return len(self._windows[key])

    def get_count(self, key: str) -> int:
        """Get current request count without recording."""
        now = time.time()
        cutoff = now - 60
        self._windows[key] = [t for t in self._windows[key] if t > cutoff]
        return len(self._windows[key])

    def cleanup(self):
        """Remove stale entries to prevent memory leaks."""
        now = time.time()
        cutoff = now - 120
        stale = [k for k, v in self._windows.items() if not v or v[-1] < cutoff]
        for k in stale:
            del self._windows[k]


_global_window = _SlidingWindow()

# ── Sensitive endpoint rate limits ────────────────────────────────────────────

_SENSITIVE_ENDPOINTS = {
    "/api/v1/auth/login":    10,   # max 10 login attempts per minute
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
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        # Extract client IP
        client_ip = request.client.host if request.client else "unknown"
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            client_ip = forwarded.split(",")[0].strip()

        path = request.url.path

        # ── Per-endpoint limits for sensitive routes ──────────────────────
        endpoint_limit = _SENSITIVE_ENDPOINTS.get(path)
        if endpoint_limit:
            ep_key = f"{client_ip}:{path}"
            ep_count = _global_window.record(ep_key)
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
        count = _global_window.record(client_ip)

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


# ── Periodic cleanup (prevents memory leak from stale IPs) ────────────────────

def _cleanup_loop():
    """Run cleanup every 5 minutes in a background thread."""
    import threading
    def _loop():
        while True:
            time.sleep(300)
            _global_window.cleanup()
    t = threading.Thread(target=_loop, daemon=True)
    t.start()

_cleanup_loop()
