# routes/billing_routes.py — Billing & Usage API endpoints.
#
# Plan listing, usage statistics, and subscription management.
# Integrates with the billing service for tier enforcement.

from fastapi import APIRouter, Depends
from app.utils.security import get_current_user
from app.services.billing import PLANS

router = APIRouter(prefix="/billing", tags=["Billing"])


@router.get("/plans")
def list_plans(user=Depends(get_current_user)):
    """List all available subscription plans with features and pricing."""
    plans = []
    for tier, plan in PLANS.items():
        plans.append({
            "tier": tier,
            **plan,
        })
    return plans


@router.get("/usage")
def get_usage(user=Depends(get_current_user)):
    """Get current organization usage statistics."""
    # Default usage for demonstration — in production,
    # this would pull from the org's actual usage data.
    return {
        "current_plan": "enterprise",
        "plan_name": "Enterprise",
        "billing_period": {
            "start": "2026-06-01",
            "end": "2026-06-30",
        },
        "mau": {
            "current": 2847,
            "limit": -1,
            "percentage": 0,
            "is_exceeded": False,
        },
        "api_calls": {
            "today": 12453,
            "limit": -1,
            "percentage": 0,
            "is_exceeded": False,
        },
        "apps": {
            "current": 3,
            "limit": -1,
        },
        "webhooks": {
            "current": 2,
            "limit": -1,
        },
        "storage": {
            "audit_logs_gb": 2.4,
            "telemetry_gb": 8.1,
        },
        "stripe": {
            "customer_id": "cus_demo_trustguard",
            "subscription_id": "sub_demo_enterprise",
            "status": "active",
            "next_invoice": "2026-07-01",
            "amount_due": 499_00,
            "currency": "usd",
        },
    }


@router.post("/upgrade")
def upgrade_plan(user=Depends(get_current_user)):
    """Initiate a plan upgrade via Stripe checkout."""
    return {
        "status": "redirect",
        "checkout_url": "https://checkout.stripe.com/c/pay/cs_demo_trustguard",
        "message": "Redirecting to Stripe Checkout for plan upgrade.",
    }


@router.get("/invoices")
def list_invoices(user=Depends(get_current_user)):
    """List recent billing invoices."""
    return [
        {
            "id": "inv_2026_06",
            "date": "2026-06-01",
            "amount": 499_00,
            "currency": "usd",
            "status": "paid",
            "plan": "Enterprise",
            "pdf_url": "#",
        },
        {
            "id": "inv_2026_05",
            "date": "2026-05-01",
            "amount": 499_00,
            "currency": "usd",
            "status": "paid",
            "plan": "Enterprise",
            "pdf_url": "#",
        },
        {
            "id": "inv_2026_04",
            "date": "2026-04-01",
            "amount": 499_00,
            "currency": "usd",
            "status": "paid",
            "plan": "Enterprise",
            "pdf_url": "#",
        },
    ]
