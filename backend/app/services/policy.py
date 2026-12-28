"""Apply the settings admins save: workspace risk policy and platform switches."""
import json

from fastapi import HTTPException

from app.models.organization import OrgMembership
from app.models.platform import PlatformSettings
from app.models.tenant_settings import TenantSettings


def apply_workspace_policy(db, user_id: int, country: str, score: int, assessment: dict) -> None:
    """Thresholds and geo-fencing. With several workspaces, the strictest wins."""
    rows = db.query(TenantSettings).join(
        OrgMembership, OrgMembership.org_id == TenantSettings.org_id,
    ).filter(OrgMembership.user_id == user_id).all()
    if not rows or assessment["decision"] == "terminate" and assessment.get("forced"):
        return

    block = max(r.block_threshold for r in rows)
    mfa = max(r.mfa_threshold for r in rows)
    decision = "terminate" if score < block else "mfa" if score <= mfa else "allow"

    for r in rows:
        listed = {str(c).upper() for c in json.loads(r.geo_countries or "[]")}
        if country in ("Unknown", "Local") or not listed:
            continue
        if (r.geo_mode == "allow" and country not in listed) or (r.geo_mode == "block" and country in listed):
            decision = "terminate"
            assessment["breakdown"].append({"factor": f"Geo-fencing ({country})", "penalty": 0})

    assessment["decision"] = decision
    assessment["session_terminated"] = decision == "terminate"


def platform_settings(db):
    return db.query(PlatformSettings).first()


def check_signups_open(db) -> None:
    s = platform_settings(db)
    if s and (s.maintenance_mode or not s.allow_signups):
        raise HTTPException(status_code=403, detail="New signups are closed right now.")


def check_maintenance(db, user) -> None:
    s = platform_settings(db)
    if s and s.maintenance_mode and not user.is_superadmin:
        raise HTTPException(status_code=503, detail="TrustGuard is under maintenance. Try again later.")
