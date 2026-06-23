# routes/billing_razorpay.py — Razorpay checkout + webhook (Phase 5).
#
#   GET  /api/v1/billing/razorpay/plans            — plans with Razorpay plan ids
#   POST /api/v1/billing/razorpay/create-subscription — start a subscription
#   POST /api/v1/billing/razorpay/cancel           — cancel (honors cycle end)
#   POST /api/v1/billing/razorpay/webhook          — HMAC-verified event listener

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db, SessionLocal
from app.models.organization import Organization, OrgMembership
from app.services import billing_razorpay as rzp
from app.services.billing import PLANS
from app.utils.security import get_current_user

logger = logging.getLogger("trustguard.razorpay_routes")

router = APIRouter(prefix="/billing/razorpay", tags=["Billing — Razorpay"])


class SubscribeRequest(BaseModel):
    org_id: int
    plan_id: str


class CancelRequest(BaseModel):
    org_id: int


def _require_org_admin(db: Session, org_id: int, user_id: int) -> Organization:
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    membership = db.query(OrgMembership).filter(
        OrgMembership.org_id == org_id,
        OrgMembership.user_id == user_id,
    ).first()
    if not membership or membership.role not in ("owner", "admin"):
        raise HTTPException(status_code=403, detail="Only org owners/admins can manage billing")
    return org


@router.get("/plans")
def list_plans(user=Depends(get_current_user)):
    """List plans with their Razorpay plan ids attached."""
    plans = []
    for tier, plan in PLANS.items():
        data = {"tier": tier, **plan}
        if tier == "pro" and settings.RAZORPAY_PLAN_PRO:
            data["razorpay_plan_id"] = settings.RAZORPAY_PLAN_PRO
        elif tier == "enterprise" and settings.RAZORPAY_PLAN_ENTERPRISE:
            data["razorpay_plan_id"] = settings.RAZORPAY_PLAN_ENTERPRISE
        plans.append(data)
    return {"provider": "razorpay", "configured": rzp.is_configured(),
            "key_id": settings.RAZORPAY_KEY_ID or None, "plans": plans}


@router.post("/create-subscription")
def create_subscription(
    body: SubscribeRequest,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Create a Razorpay subscription and return the hosted checkout URL."""
    if not rzp.is_configured():
        raise HTTPException(status_code=503, detail="Razorpay not configured")

    org = _require_org_admin(db, body.org_id, user.id)

    # Ensure a Razorpay customer exists
    if not org.razorpay_customer_id:
        org.razorpay_customer_id = rzp.create_customer(user.email, org.name)

    try:
        sub = rzp.create_subscription(body.plan_id, org.razorpay_customer_id)
    except Exception as e:
        logger.error(f"Razorpay subscription error: {e}")
        raise HTTPException(status_code=500, detail=f"Razorpay error: {e}")

    org.billing_provider = "razorpay"
    org.razorpay_subscription_id = sub.get("id")
    org.subscription_status = "created"
    db.commit()

    return {
        "subscription_id": sub.get("id"),
        "checkout_url": sub.get("short_url"),
        "key_id": settings.RAZORPAY_KEY_ID,
        "status": sub.get("status"),
    }


@router.post("/cancel")
def cancel_subscription(
    body: CancelRequest,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Cancel a Razorpay subscription at the end of the current billing cycle."""
    org = _require_org_admin(db, body.org_id, user.id)
    if not org.razorpay_subscription_id:
        raise HTTPException(status_code=404, detail="No Razorpay subscription for this organization")

    try:
        rzp.cancel_subscription(org.razorpay_subscription_id, at_cycle_end=True)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Razorpay error: {e}")

    org.subscription_status = "canceling"  # stays active until cycle end
    db.commit()
    return {"message": "Subscription will cancel at the end of the billing cycle."}


@router.post("/webhook")
async def razorpay_webhook(request: Request):
    """
    Razorpay webhook listener — HMAC-SHA256 verified.

    Events handled:
      subscription.activated / subscription.charged → activate + set tier
      subscription.cancelled                        → downgrade to free
      subscription.halted / payment.failed          → mark past_due (402)
    """
    payload = await request.body()
    signature = request.headers.get("X-Razorpay-Signature", "")

    if not rzp.verify_webhook_signature(payload, signature):
        raise HTTPException(status_code=400, detail="Invalid signature")

    import json
    event = json.loads(payload)
    event_type = event.get("event", "")
    logger.info(f"Razorpay webhook: {event_type}")

    sub_entity = (
        event.get("payload", {}).get("subscription", {}).get("entity", {})
    )
    subscription_id = sub_entity.get("id")
    plan_id = sub_entity.get("plan_id")

    db = SessionLocal()
    try:
        if not subscription_id:
            return {"status": "ignored"}

        org = db.query(Organization).filter(
            Organization.razorpay_subscription_id == subscription_id
        ).first()
        if not org:
            return {"status": "no_org"}

        if event_type in ("subscription.activated", "subscription.charged"):
            tier = rzp.plan_tier_for(plan_id)
            org.subscription_status = "active"
            org.plan_tier = tier
            org.mau_limit = -1 if tier == "enterprise" else 10_000
            org.api_limit = -1 if tier == "enterprise" else 50_000

        elif event_type == "subscription.cancelled":
            org.subscription_status = "canceled"
            org.plan_tier = "free"
            org.mau_limit = 100
            org.api_limit = 1000
            org.razorpay_subscription_id = None

        elif event_type in ("subscription.halted", "payment.failed"):
            org.subscription_status = "past_due"

        db.commit()
    finally:
        db.close()

    return {"status": "ok"}
