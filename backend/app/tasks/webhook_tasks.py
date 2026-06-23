# tasks/webhook_tasks.py — Background webhook dispatch with exponential backoff.
#
# Replaces the threading.Thread approach with Celery tasks that:
#   - Retry up to 5 times with exponential backoff (5m, 10m, 20m, 40m, 80m)
#   - Log delivery failures
#   - Update webhook endpoint failure_count in the database

import hashlib
import hmac
import json
import logging
import urllib.request
from datetime import datetime, timezone

from app.tasks.celery_app import celery_app

logger = logging.getLogger("trustguard.webhook_tasks")


class WebhookDeliveryError(Exception):
    """Raised when a webhook delivery fails."""
    pass


def _sign_payload(payload: str, secret: str) -> str:
    """Generate HMAC-SHA256 signature for webhook payload."""
    return hmac.new(
        secret.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


@celery_app.task(
    bind=True,
    max_retries=5,
    default_retry_delay=300,      # 5 minutes base
    autoretry_for=(WebhookDeliveryError,),
    retry_backoff=True,           # Exponential backoff: 5m, 10m, 20m, 40m, 80m
    retry_backoff_max=4800,       # Cap at 80 minutes
    retry_jitter=True,            # Add randomness to prevent thundering herd
)
def dispatch_webhook(self, url: str, secret: str, event_payload: dict):
    """
    Fire a webhook with HMAC signature and exponential backoff retries.
    
    Args:
        url: The target webhook endpoint URL
        secret: HMAC signing secret
        event_payload: The event data dict to send
    """
    payload_str = json.dumps(event_payload, default=str)
    signature = _sign_payload(payload_str, secret)

    try:
        req = urllib.request.Request(
            url,
            data=payload_str.encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "X-TrustGuard-Signature": f"sha256={signature}",
                "X-TrustGuard-Event": event_payload.get("event_type", "unknown"),
                "X-TrustGuard-Delivery-ID": event_payload.get("delivery_id", ""),
                "User-Agent": "TrustGuard-Webhook/2.0",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            if 200 <= resp.status < 300:
                logger.info(f"✓ Webhook delivered to {url} (attempt {self.request.retries + 1})")
                return {"success": True, "status": resp.status, "url": url}
            else:
                raise WebhookDeliveryError(f"HTTP {resp.status}")

    except WebhookDeliveryError:
        raise  # Let Celery retry

    except Exception as e:
        logger.warning(
            f"Webhook {url} failed (attempt {self.request.retries + 1}/{self.max_retries + 1}): {e}"
        )
        raise WebhookDeliveryError(str(e))


@celery_app.task
def update_webhook_failure_count(webhook_id: int, success: bool):
    """Update the webhook endpoint's failure count in the database."""
    try:
        from app.database import SessionLocal
        from app.models.webhook import WebhookEndpoint

        db = SessionLocal()
        try:
            wh = db.query(WebhookEndpoint).filter(WebhookEndpoint.id == webhook_id).first()
            if wh:
                if success:
                    wh.failure_count = 0
                    wh.last_triggered = datetime.now(timezone.utc)
                else:
                    wh.failure_count = (wh.failure_count or 0) + 1
                    # Auto-disable after 10 consecutive failures
                    if wh.failure_count >= 10:
                        wh.is_active = False
                        logger.warning(f"Webhook {webhook_id} auto-disabled after 10 failures")
                db.commit()
        finally:
            db.close()
    except Exception as e:
        logger.error(f"Failed to update webhook failure count: {e}")
