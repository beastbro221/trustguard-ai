# routes/billing_webhook.py — Stripe webhook listener.
#
# Receives Stripe events via HMAC-verified POST requests.
# Handles: checkout completed, invoice paid/failed, subscription changes.
#
# Endpoint: POST /api/v1/billing/webhook
# This endpoint must NOT require authentication — Stripe sends the events.

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Request, HTTPException
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.models.organization import Organization

logger = logging.getLogger("trustguard.billing_webhook")

router = APIRouter(prefix="/billing", tags=["Billing Webhooks"])


def _get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.post("/webhook")
async def stripe_webhook(request: Request):
    """
    Stripe webhook listener — HMAC-verified.
    
    Events handled:
      - checkout.session.completed → Link Stripe customer to org, activate subscription
      - invoice.paid              → Confirm subscription active
      - invoice.payment_failed    → Mark subscription past_due
      - customer.subscription.updated → Sync plan tier changes
      - customer.subscription.deleted → Cancel subscription, downgrade to free
    """
    import stripe

    payload = await request.body()
    sig_header = request.headers.get("Stripe-Signature", "")

    if not settings.STRIPE_WEBHOOK_SECRET:
        logger.warning("STRIPE_WEBHOOK_SECRET not configured — skipping verification")
        raise HTTPException(status_code=500, detail="Webhook secret not configured")

    # Verify HMAC signature
    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
        )
    except stripe.error.SignatureVerificationError:
        logger.warning("Invalid Stripe webhook signature")
        raise HTTPException(status_code=400, detail="Invalid signature")
    except ValueError:
        logger.warning("Invalid Stripe webhook payload")
        raise HTTPException(status_code=400, detail="Invalid payload")

    event_type = event["type"]
    data = event["data"]["object"]

    logger.info(f"Stripe webhook received: {event_type}")

    db = SessionLocal()
    try:
        if event_type == "checkout.session.completed":
            _handle_checkout_completed(db, data)

        elif event_type == "invoice.paid":
            _handle_invoice_paid(db, data)

        elif event_type == "invoice.payment_failed":
            _handle_invoice_failed(db, data)

        elif event_type == "customer.subscription.updated":
            _handle_subscription_updated(db, data)

        elif event_type == "customer.subscription.deleted":
            _handle_subscription_deleted(db, data)

        else:
            logger.info(f"Unhandled Stripe event: {event_type}")

    finally:
        db.close()

    return {"status": "ok"}


# ── Event Handlers ────────────────────────────────────────────────────────────

def _handle_checkout_completed(db: Session, data: dict):
    """
    Link Stripe customer to organization and activate subscription.
    The checkout session metadata must contain 'org_id'.
    """
    org_id = data.get("metadata", {}).get("org_id")
    if not org_id:
        logger.warning("checkout.session.completed without org_id in metadata")
        return

    org = db.query(Organization).filter(Organization.id == int(org_id)).first()
    if not org:
        logger.warning(f"Organization {org_id} not found for checkout session")
        return

    customer_id = data.get("customer")
    subscription_id = data.get("subscription")

    org.stripe_customer_id = customer_id
    org.stripe_subscription_id = subscription_id
    org.subscription_status = "active"

    # Determine plan tier from the price ID
    price_id = None
    if "line_items" in data:
        items = data["line_items"].get("data", [])
        if items:
            price_id = items[0].get("price", {}).get("id")

    if price_id == settings.STRIPE_PRICE_ENTERPRISE:
        org.plan_tier = "enterprise"
        org.mau_limit = -1
        org.api_limit = -1
    elif price_id == settings.STRIPE_PRICE_PRO:
        org.plan_tier = "pro"
        org.mau_limit = 10_000
        org.api_limit = 50_000
    else:
        # Default to pro if price can't be resolved
        org.plan_tier = "pro"
        org.mau_limit = 10_000
        org.api_limit = 50_000

    db.commit()
    logger.info(f"✓ Org {org_id} upgraded to {org.plan_tier} (customer={customer_id})")


def _handle_invoice_paid(db: Session, data: dict):
    """Confirm subscription is active after successful payment."""
    customer_id = data.get("customer")
    org = db.query(Organization).filter(
        Organization.stripe_customer_id == customer_id
    ).first()

    if org:
        org.subscription_status = "active"
        # Update period end from the subscription
        period_end = data.get("lines", {}).get("data", [{}])[0].get("period", {}).get("end")
        if period_end:
            org.current_period_end = datetime.fromtimestamp(period_end, tz=timezone.utc)
        db.commit()
        logger.info(f"✓ Invoice paid for org {org.id}")


def _handle_invoice_failed(db: Session, data: dict):
    """Mark subscription as past_due when payment fails."""
    customer_id = data.get("customer")
    org = db.query(Organization).filter(
        Organization.stripe_customer_id == customer_id
    ).first()

    if org:
        org.subscription_status = "past_due"
        db.commit()
        logger.warning(f"⚠ Payment failed for org {org.id} — marked past_due")


def _handle_subscription_updated(db: Session, data: dict):
    """Sync subscription status and plan changes."""
    customer_id = data.get("customer")
    org = db.query(Organization).filter(
        Organization.stripe_customer_id == customer_id
    ).first()

    if not org:
        return

    org.subscription_status = data.get("status", org.subscription_status)

    # Update period end
    period_end = data.get("current_period_end")
    if period_end:
        org.current_period_end = datetime.fromtimestamp(period_end, tz=timezone.utc)

    # Check if plan tier changed
    items = data.get("items", {}).get("data", [])
    if items:
        price_id = items[0].get("price", {}).get("id")
        if price_id == settings.STRIPE_PRICE_ENTERPRISE:
            org.plan_tier = "enterprise"
            org.mau_limit = -1
            org.api_limit = -1
        elif price_id == settings.STRIPE_PRICE_PRO:
            org.plan_tier = "pro"
            org.mau_limit = 10_000
            org.api_limit = 50_000

    db.commit()
    logger.info(f"✓ Subscription updated for org {org.id}: status={org.subscription_status}")


def _handle_subscription_deleted(db: Session, data: dict):
    """Cancel subscription and downgrade to free tier."""
    customer_id = data.get("customer")
    org = db.query(Organization).filter(
        Organization.stripe_customer_id == customer_id
    ).first()

    if org:
        org.subscription_status = "canceled"
        org.plan_tier = "free"
        org.mau_limit = 100
        org.api_limit = 1000
        org.stripe_subscription_id = None
        org.current_period_end = None
        db.commit()
        logger.info(f"✓ Subscription canceled for org {org.id} — downgraded to free")
