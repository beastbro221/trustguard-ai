# middleware/usage_enforcement.py — Plan-based usage enforcement.
#
# FastAPI dependency that intercepts requests and checks:
#   1. Subscription status (402 if past_due)
#   2. MAU limits (429 if exceeded)
#   3. Daily API call limits (429 if exceeded)
#
# Usage: Add as a dependency on any route that should be gated.
#   @router.get("/endpoint", dependencies=[Depends(enforce_usage_limits)])

import logging
from datetime import datetime, timezone

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.organization import Organization, OrgMembership, OrgUsageLog
from app.models.user import User
from app.services.billing import check_mau_limit, check_api_limit
from app.utils.security import get_current_user

logger = logging.getLogger("trustguard.usage_enforcement")


def _get_user_org(db: Session, user_id: int):
    """Look up the user's primary organization."""
    membership = db.query(OrgMembership).filter(
        OrgMembership.user_id == user_id
    ).first()
    if not membership:
        return None
    return db.query(Organization).filter(Organization.id == membership.org_id).first()


def _get_daily_api_calls(db: Session, org_id: int) -> int:
    """Count today's API calls for the organization."""
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    log = db.query(OrgUsageLog).filter(
        OrgUsageLog.org_id == org_id,
        OrgUsageLog.date == today,
    ).first()
    return log.api_calls if log else 0


def _get_current_mau(db: Session, org_id: int) -> int:
    """Estimate current month's active users."""
    month = datetime.now(timezone.utc).strftime("%Y-%m")
    logs = db.query(OrgUsageLog).filter(
        OrgUsageLog.org_id == org_id,
        OrgUsageLog.date.like(f"{month}%"),
    ).all()
    return sum(log.unique_users for log in logs) if logs else 0


def _increment_api_calls(db: Session, org_id: int):
    """Increment the API call counter for today."""
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    log = db.query(OrgUsageLog).filter(
        OrgUsageLog.org_id == org_id,
        OrgUsageLog.date == today,
    ).first()

    if log:
        log.api_calls = (log.api_calls or 0) + 1
    else:
        db.add(OrgUsageLog(org_id=org_id, date=today, api_calls=1))

    db.commit()


async def enforce_usage_limits(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    FastAPI dependency that enforces plan usage limits.
    
    Raises:
        402: Payment Required — subscription is past_due or canceled
        429: Too Many Requests — MAU or API call limit exceeded
    """
    org = _get_user_org(db, current_user.id)

    # No organization = no enforcement (user hasn't set up billing yet)
    if not org:
        return

    # ── 0. Kill switch — tenant suspended by superadmin ──────────────────────
    if getattr(org, "is_suspended", False):
        logger.warning(f"Blocked request: org {org.id} is suspended")
        raise HTTPException(
            status_code=403,
            detail={
                "error": "tenant_suspended",
                "message": "This organization has been suspended. Contact support.",
                "reason": org.suspended_reason,
                "org_id": org.id,
            },
        )

    # ── 1. Check subscription status ─────────────────────────────────────────
    if org.subscription_status == "past_due":
        logger.warning(f"Blocked request: org {org.id} subscription past_due")
        raise HTTPException(
            status_code=402,
            detail={
                "error": "payment_required",
                "message": "Your subscription payment has failed. Please update your payment method.",
                "org_id": org.id,
            },
        )

    if org.subscription_status == "canceled" and org.plan_tier != "free":
        # Grace period expired — force downgrade
        org.plan_tier = "free"
        org.mau_limit = 100
        org.api_limit = 1000
        db.commit()

    # ── 2. Check MAU limit ───────────────────────────────────────────────────
    current_mau = _get_current_mau(db, org.id)
    mau_status = check_mau_limit(current_mau, org.plan_tier)

    if mau_status["is_exceeded"]:
        logger.warning(f"MAU limit exceeded: org {org.id} ({current_mau}/{mau_status['mau_limit']})")
        raise HTTPException(
            status_code=429,
            detail={
                "error": "mau_limit_exceeded",
                "message": f"Monthly Active User limit exceeded ({current_mau}/{mau_status['mau_limit']}). Upgrade your plan.",
                "current": current_mau,
                "limit": mau_status["mau_limit"],
                "plan": org.plan_tier,
            },
        )

    # ── 3. Check daily API call limit ────────────────────────────────────────
    daily_calls = _get_daily_api_calls(db, org.id)
    api_status = check_api_limit(daily_calls, org.plan_tier)

    if api_status["is_exceeded"]:
        logger.warning(f"API limit exceeded: org {org.id} ({daily_calls}/{api_status['api_limit']})")
        raise HTTPException(
            status_code=429,
            detail={
                "error": "api_limit_exceeded",
                "message": f"Daily API call limit exceeded ({daily_calls}/{api_status['api_limit']}). Upgrade your plan.",
                "current": daily_calls,
                "limit": api_status["api_limit"],
                "plan": org.plan_tier,
            },
        )

    # ── 4. Track the API call ────────────────────────────────────────────────
    _increment_api_calls(db, org.id)
