# middleware/metrics.py — Prometheus metrics middleware.
#
# Tracks HTTP request count, latency, and error rates per endpoint.
# Metrics are exposed at GET /metrics for Prometheus scraping.

import time
import logging

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger("trustguard.metrics")

try:
    from prometheus_client import Counter, Histogram, Gauge

    REQUEST_COUNT = Counter(
        "trustguard_http_requests_total",
        "Total HTTP requests",
        ["method", "endpoint", "status_code"],
    )

    REQUEST_LATENCY = Histogram(
        "trustguard_http_request_duration_seconds",
        "HTTP request latency in seconds",
        ["method", "endpoint"],
        buckets=[0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0],
    )

    ACTIVE_REQUESTS = Gauge(
        "trustguard_http_requests_active",
        "Number of active HTTP requests",
    )

    DB_QUERY_LATENCY = Histogram(
        "trustguard_db_query_duration_seconds",
        "Database query latency in seconds",
        ["operation"],
        buckets=[0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.5, 1.0],
    )

    PROMETHEUS_AVAILABLE = True

except ImportError:
    PROMETHEUS_AVAILABLE = False
    logger.info("prometheus-client not installed — metrics disabled")


class PrometheusMiddleware(BaseHTTPMiddleware):
    """
    Middleware that records HTTP metrics for Prometheus.
    
    Metrics:
      - trustguard_http_requests_total (counter)
      - trustguard_http_request_duration_seconds (histogram)
      - trustguard_http_requests_active (gauge)
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        if not PROMETHEUS_AVAILABLE:
            return await call_next(request)

        method = request.method
        # Normalize path to avoid high-cardinality labels
        path = request.url.path
        # Strip IDs from paths: /api/v1/apps/123 → /api/v1/apps/{id}
        parts = path.split("/")
        normalized = "/".join(
            "{id}" if p.isdigit() else p for p in parts
        )

        ACTIVE_REQUESTS.inc()
        start = time.time()

        try:
            response = await call_next(request)
            status_code = response.status_code
        except Exception as e:
            status_code = 500
            raise
        finally:
            duration = time.time() - start
            ACTIVE_REQUESTS.dec()
            REQUEST_COUNT.labels(method=method, endpoint=normalized, status_code=status_code).inc()
            REQUEST_LATENCY.labels(method=method, endpoint=normalized).observe(duration)

        return response
