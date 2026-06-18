# services/billing.py — MAU tracking and tier enforcement.
#
# Tracks Monthly Active Users per organization.
# Enforces plan limits: free=100 MAU, pro=10K, enterprise=unlimited.

import logging
from datetime import datetime, timezone

logger = logging.getLogger("trustguard.billing")

# ── Plan definitions ──────────────────────────────────────────────────────────

PLANS = {
    "free": {
        "name": "Free",
        "mau_limit": 100,
        "api_daily_limit": 1000,
        "apps_limit": 2,
        "webhooks_limit": 1,
        "features": ["basic_trust_scoring", "single_app"],
        "price_monthly": 0,
    },
    "pro": {
        "name": "Professional",
        "mau_limit": 10_000,
        "api_daily_limit": 50_000,
        "apps_limit": 20,
        "webhooks_limit": 10,
        "features": [
            "basic_trust_scoring", "behavioral_biometrics", "geo_velocity",
            "device_fingerprinting", "mfa", "webhook_events",
            "compliance_reports", "priority_support",
        ],
        "price_monthly": 99,
    },
    "enterprise": {
        "name": "Enterprise",
        "mau_limit": -1,  # unlimited
        "api_daily_limit": -1,
        "apps_limit": -1,
        "webhooks_limit": -1,
        "features": [
            "basic_trust_scoring", "behavioral_biometrics", "geo_velocity",
            "device_fingerprinting", "mfa", "webhook_events",
            "compliance_reports", "siem_integration", "sso_saml",
            "threat_intelligence", "custom_policies", "whitelabel",
            "dedicated_support", "sla_99_99",
        ],
        "price_monthly": 499,
    },
}


def get_plan(tier: str) -> dict:
    """Get plan details by tier name."""
    return PLANS.get(tier, PLANS["free"])


def check_mau_limit(current_mau: int, plan_tier: str) -> dict:
    """
    Check if organization is within MAU limit.
    Returns usage info and whether the limit is exceeded.
    """
    plan = get_plan(plan_tier)
    limit = plan["mau_limit"]

    if limit == -1:  # unlimited
        return {
            "mau_current": current_mau,
            "mau_limit": -1,
            "mau_percentage": 0,
            "is_exceeded": False,
            "plan": plan["name"],
        }

    percentage = round((current_mau / limit) * 100, 1) if limit > 0 else 0

    return {
        "mau_current": current_mau,
        "mau_limit": limit,
        "mau_percentage": percentage,
        "is_exceeded": current_mau >= limit,
        "is_warning": percentage >= 80,
        "plan": plan["name"],
    }


def check_api_limit(daily_calls: int, plan_tier: str) -> dict:
    """Check if daily API call limit is exceeded."""
    plan = get_plan(plan_tier)
    limit = plan["api_daily_limit"]

    if limit == -1:
        return {"api_calls": daily_calls, "api_limit": -1, "is_exceeded": False}

    return {
        "api_calls": daily_calls,
        "api_limit": limit,
        "api_percentage": round((daily_calls / limit) * 100, 1) if limit > 0 else 0,
        "is_exceeded": daily_calls >= limit,
    }


def get_usage_summary(org_id: int, db) -> dict:
    """
    Build a usage summary for an organization.
    """
    from app.models.organization import OrgUsageLog

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    month = datetime.now(timezone.utc).strftime("%Y-%m")

    # Today's usage
    today_log = db.query(OrgUsageLog).filter(
        OrgUsageLog.org_id == org_id,
        OrgUsageLog.date == today
    ).first()

    # This month's total unique users (MAU approximation)
    month_logs = db.query(OrgUsageLog).filter(
        OrgUsageLog.org_id == org_id,
        OrgUsageLog.date.like(f"{month}%")
    ).all()

    total_api_today = today_log.api_calls if today_log else 0
    total_auth_today = today_log.auth_events if today_log else 0
    mau = sum(log.unique_users for log in month_logs) if month_logs else 0

    return {
        "api_calls_today": total_api_today,
        "auth_events_today": total_auth_today,
        "mau_estimate": mau,
        "days_tracked": len(month_logs),
    }
