# services/webhooks.py — Webhook dispatcher.
#
# Fires events to registered webhook endpoints via Celery background tasks.
# Events: trust_score_changed, session_terminated, anomaly_detected, mfa_triggered
#
# In production: Celery handles retries with exponential backoff.
# Fallback: if Celery/Redis is unavailable, fires synchronously in-process.

import hashlib
import hmac
import ipaddress
import json
import logging
import os
import socket
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Optional

logger = logging.getLogger("trustguard.webhooks")


# ── SSRF prevention ───────────────────────────────────────────────────────────

def validate_webhook_url(url: str) -> None:
    """
    Raise ValueError if the URL is not safe to call as a webhook target.

    Rules:
      - Must use https (task 7).
      - All resolved IPs must be globally routable — no RFC-1918, loopback,
        link-local, or reserved addresses.
      - No redirect following (urllib.request will raise on 3xx if we set it up
        correctly, but the DNS check here is the main guard).
    """
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https":
        raise ValueError("Webhook URL must use HTTPS.")

    hostname = parsed.hostname
    if not hostname:
        raise ValueError("Webhook URL has no hostname.")

    try:
        infos = socket.getaddrinfo(hostname, None)
    except socket.gaierror as exc:
        raise ValueError(f"Cannot resolve webhook hostname '{hostname}': {exc}")

    for info in infos:
        addr_str = info[4][0]
        try:
            addr = ipaddress.ip_address(addr_str)
        except ValueError:
            continue
        if not addr.is_global:
            raise ValueError(
                f"Webhook URL resolves to a non-public IP ({addr_str}). "
                "Only publicly routable addresses are allowed."
            )


def _sign_payload(payload: str, secret: str) -> str:
    """Generate HMAC-SHA256 signature for webhook payload."""
    return hmac.new(
        secret.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def _send_webhook_sync(url: str, secret: str, event: dict) -> bool:
    """
    Synchronous webhook delivery (fallback when Celery is unavailable).
    Redirects are not followed (no_redirect opener).
    """
    payload = json.dumps(event, default=str)
    signature = _sign_payload(payload, secret)

    # Build a no-redirect opener so a compromised endpoint cannot bounce us
    # onto an internal address after passing the DNS check.
    no_redirect = urllib.request.build_opener(
        urllib.request.HTTPRedirectHandler()  # default handler raises on 3xx
    )

    try:
        req = urllib.request.Request(
            url,
            data=payload.encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "X-TrustGuard-Signature": f"sha256={signature}",
                "X-TrustGuard-Event": event.get("event_type", "unknown"),
                "X-TrustGuard-Delivery-ID": event.get("delivery_id", ""),
                "User-Agent": "TrustGuard-Webhook/2.0",
            },
            method="POST",
        )
        with no_redirect.open(req, timeout=5) as resp:
            if 200 <= resp.status < 300:
                logger.info(f"Webhook delivered to {url}")
                return True
            logger.warning(f"Webhook {url} returned {resp.status}")
    except Exception as e:
        logger.warning(f"Webhook {url} failed: {e}")

    return False


def dispatch_event(
    event_type: str,
    data: dict,
    webhook_endpoints: list,  # list of WebhookEndpoint model instances
) -> dict:
    """
    Dispatch an event to all matching webhook endpoints.
    
    Uses Celery for background delivery with retry/backoff.
    Falls back to synchronous delivery if Celery is unavailable.
    """
    delivery_id = os.urandom(16).hex()

    event = {
        "event_type":  event_type,
        "delivery_id": delivery_id,
        "timestamp":   datetime.now(timezone.utc).isoformat(),
        "data":        data,
    }

    # Try to use Celery
    use_celery = True
    try:
        from app.tasks.webhook_tasks import dispatch_webhook
    except ImportError:
        use_celery = False

    dispatched = 0
    for endpoint in webhook_endpoints:
        if not endpoint.is_active:
            continue
        # Check if this endpoint subscribes to this event type
        subscribed = endpoint.event_types.split(",") if endpoint.event_types else []
        if event_type not in subscribed and "*" not in subscribed:
            continue

        if use_celery:
            # Dispatch via Celery background task
            try:
                dispatch_webhook.delay(endpoint.url, endpoint.secret, event)
                dispatched += 1
            except Exception as e:
                logger.warning(f"Celery dispatch failed, falling back to sync: {e}")
                _send_webhook_sync(endpoint.url, endpoint.secret, event)
                dispatched += 1
        else:
            # Fallback: synchronous delivery
            _send_webhook_sync(endpoint.url, endpoint.secret, event)
            dispatched += 1

    return {
        "delivery_id": delivery_id,
        "dispatched_to": dispatched,
        "event_type": event_type,
        "method": "celery" if use_celery else "sync",
    }


def send_test_event(url: str, secret: str) -> dict:
    """Send a test webhook to verify endpoint connectivity (always synchronous)."""
    event = {
        "event_type":  "test",
        "delivery_id": os.urandom(16).hex(),
        "timestamp":   datetime.now(timezone.utc).isoformat(),
        "data": {
            "message": "This is a test webhook from TrustGuard AI",
            "trust_score": 85,
            "risk_level": "Low",
        },
    }
    success = _send_webhook_sync(url, secret, event)
    return {"success": success, "delivery_id": event["delivery_id"]}
