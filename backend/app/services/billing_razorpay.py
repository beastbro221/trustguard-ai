# services/billing_razorpay.py — Razorpay billing provider (Phase 5).
#
# Second billing option alongside Stripe. Uses the `razorpay` SDK with lazy
# imports and HMAC-SHA256 webhook signature verification.

import hashlib
import hmac
import logging
from typing import Optional

from app.config import settings

logger = logging.getLogger("trustguard.razorpay")


class RazorpayUnavailable(Exception):
    pass


def is_configured() -> bool:
    return bool(settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET)


def _client():
    if not is_configured():
        raise RazorpayUnavailable("Razorpay keys are not configured.")
    try:
        import razorpay
    except ImportError as e:
        raise RazorpayUnavailable(
            "The 'razorpay' package is required. Install it with: pip install razorpay"
        ) from e
    client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
    return client


def create_customer(email: str, name: str) -> Optional[str]:
    """Create a Razorpay customer. Returns the customer id (or None on failure)."""
    try:
        client = _client()
        customer = client.customer.create({"email": email, "name": name, "fail_existing": 0})
        return customer["id"]
    except Exception as e:
        logger.error(f"Razorpay customer create failed: {e}")
        return None


def create_subscription(plan_id: str, customer_id: Optional[str] = None,
                        total_count: int = 12) -> dict:
    """
    Create a Razorpay subscription for the given plan.
    `total_count` is the number of billing cycles (e.g. 12 monthly cycles).
    Returns the subscription object (contains id + short_url for checkout).
    """
    client = _client()
    payload = {
        "plan_id": plan_id,
        "customer_notify": 1,
        "total_count": total_count,
    }
    if customer_id:
        payload["customer_id"] = customer_id
    return client.subscription.create(payload)


def cancel_subscription(subscription_id: str, at_cycle_end: bool = True) -> dict:
    """Cancel a Razorpay subscription (honoring the cycle by default)."""
    client = _client()
    return client.subscription.cancel(subscription_id, {"cancel_at_cycle_end": 1 if at_cycle_end else 0})


def verify_webhook_signature(payload: bytes, signature: str) -> bool:
    """Verify a Razorpay webhook HMAC-SHA256 signature."""
    if not settings.RAZORPAY_WEBHOOK_SECRET:
        return False
    expected = hmac.new(
        settings.RAZORPAY_WEBHOOK_SECRET.encode("utf-8"),
        payload,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature or "")


def plan_tier_for(plan_id: str) -> str:
    """Map a Razorpay plan id back to an internal tier."""
    if plan_id and plan_id == settings.RAZORPAY_PLAN_ENTERPRISE:
        return "enterprise"
    if plan_id and plan_id == settings.RAZORPAY_PLAN_PRO:
        return "pro"
    return "pro"
