# services/webhooks.py — Real-time webhook dispatcher.
#
# Fires HTTP POST to registered webhook URLs when trust events occur.
# Events: trust_score_changed, session_terminated, anomaly_detected, mfa_triggered
# Includes HMAC-SHA256 signature for verification.

import hashlib
import hmac
import json
import logging
import threading
import time
import urllib.request
from datetime import datetime, timezone
from typing import Optional

logger = logging.getLogger("trustguard.webhooks")


def _sign_payload(payload: str, secret: str) -> str:
    """Generate HMAC-SHA256 signature for webhook payload."""
    return hmac.new(
        secret.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def _send_webhook(url: str, secret: str, event: dict, retries: int = 3) -> bool:
    """
    Send webhook with retry and exponential backoff.
    Returns True if delivered successfully.
    """
    payload = json.dumps(event, default=str)
    signature = _sign_payload(payload, secret)

    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(
                url,
                data=payload.encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "X-TrustGuard-Signature": f"sha256={signature}",
                    "X-TrustGuard-Event": event.get("event_type", "unknown"),
                    "X-TrustGuard-Delivery-ID": event.get("delivery_id", ""),
                    "User-Agent": "TrustGuard-Webhook/1.0",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                if 200 <= resp.status < 300:
                    logger.info(f"Webhook delivered to {url} (attempt {attempt})")
                    return True
                logger.warning(f"Webhook {url} returned {resp.status} (attempt {attempt})")
        except Exception as e:
            logger.warning(f"Webhook {url} failed (attempt {attempt}): {e}")

        if attempt < retries:
            delay = 2 ** attempt  # 2, 4, 8 seconds
            time.sleep(delay)

    logger.error(f"Webhook {url} failed after {retries} attempts")
    return False


def dispatch_event(
    event_type: str,
    data: dict,
    webhook_endpoints: list,  # list of WebhookEndpoint model instances
) -> dict:
    """
    Dispatch an event to all matching webhook endpoints.
    Runs in background threads so it doesn't block the request.

    Returns stats about dispatch.
    """
    import os
    delivery_id = os.urandom(16).hex()

    event = {
        "event_type":  event_type,
        "delivery_id": delivery_id,
        "timestamp":   datetime.now(timezone.utc).isoformat(),
        "data":        data,
    }

    dispatched = 0
    for endpoint in webhook_endpoints:
        if not endpoint.is_active:
            continue
        # Check if this endpoint subscribes to this event type
        subscribed = endpoint.event_types.split(",") if endpoint.event_types else []
        if event_type not in subscribed and "*" not in subscribed:
            continue

        # Fire in background thread
        threading.Thread(
            target=_send_webhook,
            args=(endpoint.url, endpoint.secret, event),
            daemon=True,
        ).start()
        dispatched += 1

    return {
        "delivery_id": delivery_id,
        "dispatched_to": dispatched,
        "event_type": event_type,
    }


def send_test_event(url: str, secret: str) -> dict:
    """Send a test webhook to verify endpoint connectivity."""
    import os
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
    success = _send_webhook(url, secret, event, retries=1)
    return {"success": success, "delivery_id": event["delivery_id"]}
