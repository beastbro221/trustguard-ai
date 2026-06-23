# routes/billing_routes.py — Billing & Usage API endpoints.
#
# Live Stripe integration: checkout sessions, customer portal,
# real usage statistics, and invoice retrieval.

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import Optional

from app.config import settings
from app.database import get_db
from app.models.organization import Organization, OrgMembership
from app.services.billing import PLANS, check_mau_limit, check_api_limit, get_usage_summary
from app.utils.security import get_current_user

logger = logging.getLogger("trustguard.billing")

router = APIRouter(prefix="/billing", tags=["Billing"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class CheckoutRequest(BaseModel):
    org_id: int
    price_id: str    # Stripe Price ID (STRIPE_PRICE_PRO or STRIPE_PRICE_ENTERPRISE)


class PortalRequest(BaseModel):
    org_id: int


# ── Helpers ───────────────────────────────────────────────────────────────────

def _get_user_org(db: Session, user_id: int) -> Optional[Organization]:
    """Get the first organization the user belongs to."""
    membership = db.query(OrgMembership).filter(
        OrgMembership.user_id == user_id
    ).first()
    if not membership:
        return None
    return db.query(Organization).filter(Organization.id == membership.org_id).first()


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/plans")
def list_plans(user=Depends(get_current_user)):
    """List all available subscription plans with features and pricing."""
    plans = []
    for tier, plan in PLANS.items():
        plan_data = {
            "tier": tier,
            **plan,
        }
        # Attach Stripe price IDs for checkout
        if tier == "pro" and settings.STRIPE_PRICE_PRO:
            plan_data["stripe_price_id"] = settings.STRIPE_PRICE_PRO
        elif tier == "enterprise" and settings.STRIPE_PRICE_ENTERPRISE:
            plan_data["stripe_price_id"] = settings.STRIPE_PRICE_ENTERPRISE
        plans.append(plan_data)
    return plans


@router.get("/usage")
def get_usage(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Get real usage statistics for the user's organization."""
    org = _get_user_org(db, user.id)

    # If user has no org, return sensible defaults
    if not org:
        return {
            "current_plan": "free",
            "plan_name": "Free",
            "billing_period": {
                "start": datetime.now(timezone.utc).replace(day=1).strftime("%Y-%m-%d"),
                "end": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            },
            "mau": {"current": 0, "limit": 100, "percentage": 0, "is_exceeded": False},
            "api_calls": {"today": 0, "limit": 1000, "percentage": 0, "is_exceeded": False},
            "apps": {"current": 0, "limit": 2},
            "webhooks": {"current": 0, "limit": 1},
            "storage": {"audit_logs_gb": 0, "telemetry_gb": 0},
            "stripe": None,
        }

    # Real usage from database
    usage = get_usage_summary(org.id, db)
    plan = PLANS.get(org.plan_tier, PLANS["free"])
    mau_status = check_mau_limit(usage["mau_estimate"], org.plan_tier)
    api_status = check_api_limit(usage["api_calls_today"], org.plan_tier)

    # Count apps and webhooks
    from app.models.oauth_app import OAuthApp
    from app.models.webhook import WebhookEndpoint
    app_count = db.query(OAuthApp).filter(OAuthApp.owner_id == user.id).count()
    webhook_count = db.query(WebhookEndpoint).filter(WebhookEndpoint.user_id == user.id).count()

    result = {
        "current_plan": org.plan_tier,
        "plan_name": plan["name"],
        "billing_period": {
            "start": datetime.now(timezone.utc).replace(day=1).strftime("%Y-%m-%d"),
            "end": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        },
        "mau": {
            "current": mau_status["mau_current"],
            "limit": mau_status["mau_limit"],
            "percentage": mau_status["mau_percentage"],
            "is_exceeded": mau_status["is_exceeded"],
        },
        "api_calls": {
            "today": api_status["api_calls"],
            "limit": api_status["api_limit"],
            "percentage": api_status.get("api_percentage", 0),
            "is_exceeded": api_status["is_exceeded"],
        },
        "apps": {"current": app_count, "limit": plan["apps_limit"]},
        "webhooks": {"current": webhook_count, "limit": plan["webhooks_limit"]},
        "storage": {"audit_logs_gb": 0, "telemetry_gb": 0},
    }

    # Attach Stripe info if available
    if org.stripe_customer_id:
        result["stripe"] = {
            "customer_id": org.stripe_customer_id,
            "subscription_id": org.stripe_subscription_id,
            "status": org.subscription_status,
            "next_invoice": org.current_period_end.strftime("%Y-%m-%d") if org.current_period_end else None,
            "amount_due": plan["price_monthly"] * 100,  # cents
            "currency": "usd",
        }
    else:
        result["stripe"] = None

    return result


@router.post("/create-checkout-session")
def create_checkout_session(
    body: CheckoutRequest,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Create a Stripe Checkout Session for plan upgrade."""
    import stripe
    stripe.api_key = settings.STRIPE_SECRET_KEY

    if not settings.STRIPE_SECRET_KEY:
        raise HTTPException(status_code=503, detail="Stripe not configured")

    org = db.query(Organization).filter(Organization.id == body.org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    # Verify user is org admin/owner
    membership = db.query(OrgMembership).filter(
        OrgMembership.org_id == body.org_id,
        OrgMembership.user_id == user.id,
    ).first()
    if not membership or membership.role not in ("owner", "admin"):
        raise HTTPException(status_code=403, detail="Only org owners/admins can manage billing")

    try:
        session = stripe.checkout.Session.create(
            mode="subscription",
            payment_method_types=["card"],
            line_items=[{"price": body.price_id, "quantity": 1}],
            success_url=f"{settings.FRONTEND_URL}?billing=success",
            cancel_url=f"{settings.FRONTEND_URL}?billing=canceled",
            metadata={"org_id": str(org.id)},
            customer_email=user.email if not org.stripe_customer_id else None,
            customer=org.stripe_customer_id or None,
        )
        return {"checkout_url": session.url, "session_id": session.id}
    except stripe.error.StripeError as e:
        logger.error(f"Stripe checkout error: {e}")
        raise HTTPException(status_code=500, detail=f"Stripe error: {str(e)}")


@router.post("/create-portal-session")
def create_portal_session(
    body: PortalRequest,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Create a Stripe Customer Portal session for subscription management."""
    import stripe
    stripe.api_key = settings.STRIPE_SECRET_KEY

    if not settings.STRIPE_SECRET_KEY:
        raise HTTPException(status_code=503, detail="Stripe not configured")

    org = db.query(Organization).filter(Organization.id == body.org_id).first()
    if not org or not org.stripe_customer_id:
        raise HTTPException(status_code=404, detail="No Stripe customer found for this organization")

    try:
        session = stripe.billing_portal.Session.create(
            customer=org.stripe_customer_id,
            return_url=f"{settings.FRONTEND_URL}?page=billing",
        )
        return {"portal_url": session.url}
    except stripe.error.StripeError as e:
        logger.error(f"Stripe portal error: {e}")
        raise HTTPException(status_code=500, detail=f"Stripe error: {str(e)}")


@router.get("/subscription")
def get_subscription(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Get current subscription status from the database."""
    org = _get_user_org(db, user.id)
    if not org:
        return {"status": "no_org", "plan_tier": "free"}

    return {
        "org_id": org.id,
        "plan_tier": org.plan_tier,
        "subscription_status": org.subscription_status,
        "stripe_customer_id": org.stripe_customer_id,
        "stripe_subscription_id": org.stripe_subscription_id,
        "current_period_end": org.current_period_end.isoformat() if org.current_period_end else None,
    }


@router.get("/invoices")
def list_invoices(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """List recent invoices from Stripe."""
    org = _get_user_org(db, user.id)

    if not org or not org.stripe_customer_id or not settings.STRIPE_SECRET_KEY:
        # Return empty list if Stripe is not configured or no customer
        return []

    import stripe
    stripe.api_key = settings.STRIPE_SECRET_KEY

    try:
        invoices = stripe.Invoice.list(
            customer=org.stripe_customer_id,
            limit=10,
        )
        return [
            {
                "id": inv.id,
                "date": datetime.fromtimestamp(inv.created, tz=timezone.utc).strftime("%Y-%m-%d"),
                "amount": inv.amount_due,
                "currency": inv.currency,
                "status": inv.status,
                "plan": org.plan_tier.capitalize(),
                "pdf_url": inv.invoice_pdf or "#",
            }
            for inv in invoices.data
        ]
    except stripe.error.StripeError as e:
        logger.error(f"Failed to fetch invoices: {e}")
        return []


@router.post("/upgrade")
def upgrade_plan(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Legacy upgrade endpoint — redirects to checkout session creation."""
    org = _get_user_org(db, user.id)

    if not settings.STRIPE_SECRET_KEY or not settings.STRIPE_PRICE_PRO:
        return {
            "status": "not_configured",
            "message": "Stripe billing is not yet configured. Contact support.",
        }

    if not org:
        return {
            "status": "no_org",
            "message": "Create an organization first before upgrading.",
        }

    return {
        "status": "redirect",
        "message": "Use POST /billing/create-checkout-session with your org_id and desired price_id.",
        "price_ids": {
            "pro": settings.STRIPE_PRICE_PRO,
            "enterprise": settings.STRIPE_PRICE_ENTERPRISE,
        },
    }
