# routes/tenant_settings.py — Admin (tenant owner) workspace settings.
#
#   GET /api/v1/orgs/{org_id}/settings — fetch risk config (MFA, policy, geo)
#   PUT /api/v1/orgs/{org_id}/settings — update risk config
#
# Tenant-scoped: only the org's owner/admin may read or write.

import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import Optional, List

from app.database import get_db
from app.models.organization import OrgMembership, Organization
from app.models.tenant_settings import TenantSettings
from app.services.audit_logger import log_event
from app.utils.security import get_current_user

router = APIRouter(prefix="/orgs", tags=["Tenant Settings"])


class SettingsUpdate(BaseModel):
    require_mfa: Optional[bool] = None
    mfa_threshold: Optional[int] = None
    block_threshold: Optional[int] = None
    geo_mode: Optional[str] = None             # off | allow | block
    geo_countries: Optional[List[str]] = None


def _require_admin(db: Session, org_id: int, user_id: int):
    m = db.query(OrgMembership).filter(
        OrgMembership.org_id == org_id,
        OrgMembership.user_id == user_id,
    ).first()
    if not m or m.role not in ("owner", "admin"):
        raise HTTPException(status_code=403, detail="Organization admin access required")


def _get_or_create(db: Session, org_id: int) -> TenantSettings:
    s = db.query(TenantSettings).filter(TenantSettings.org_id == org_id).first()
    if not s:
        s = TenantSettings(org_id=org_id, **{
            "require_mfa": TenantSettings.DEFAULTS["require_mfa"],
            "mfa_threshold": TenantSettings.DEFAULTS["mfa_threshold"],
            "block_threshold": TenantSettings.DEFAULTS["block_threshold"],
            "geo_mode": TenantSettings.DEFAULTS["geo_mode"],
            "geo_countries": json.dumps(TenantSettings.DEFAULTS["geo_countries"]),
        })
        db.add(s)
        db.commit()
        db.refresh(s)
    return s


@router.get("/{org_id}/settings")
def get_settings(org_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
    _require_admin(db, org_id, user.id)
    return _get_or_create(db, org_id).to_dict()


@router.put("/{org_id}/settings")
def update_settings(
    org_id: int,
    body: SettingsUpdate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    _require_admin(db, org_id, user.id)
    s = _get_or_create(db, org_id)

    if body.require_mfa is not None:
        s.require_mfa = body.require_mfa
    if body.mfa_threshold is not None:
        s.mfa_threshold = max(0, min(100, body.mfa_threshold))
    if body.block_threshold is not None:
        s.block_threshold = max(0, min(100, body.block_threshold))
    if body.geo_mode is not None:
        if body.geo_mode not in ("off", "allow", "block"):
            raise HTTPException(status_code=400, detail="geo_mode must be off | allow | block")
        s.geo_mode = body.geo_mode
    if body.geo_countries is not None:
        s.geo_countries = json.dumps([c.strip().upper() for c in body.geo_countries if c.strip()])

    db.commit()
    db.refresh(s)

    log_event(db, event_type="POLICY_UPDATED",
              message=f"Workspace risk policy updated for org {org_id} by '{user.username}'",
              severity="warning", user_id=user.id, extra={"org_id": org_id})

    return s.to_dict()


# ── Domain verification (onboarding wizard) ───────────────────────────────────

class DomainVerifyRequest(BaseModel):
    domain: Optional[str] = None


@router.get("/{org_id}/domain")
def get_domain(org_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
    """Return domain + the DNS TXT token the tenant should publish to verify ownership."""
    _require_admin(db, org_id, user.id)
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    import hashlib
    token = "trustguard-verify=" + hashlib.sha256(f"{org_id}:{org.slug}".encode()).hexdigest()[:32]
    return {
        "domain": org.domain,
        "verified": bool(org.domain_verified),
        "dns_record": {"type": "TXT", "host": "@", "value": token},
    }


@router.post("/{org_id}/verify-domain")
def verify_domain(
    org_id: int,
    body: DomainVerifyRequest,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """
    Mark the workspace domain as verified.

    A production deployment performs a live DNS TXT lookup here. For now this
    records the domain and flips the verified flag once the admin confirms.
    """
    _require_admin(db, org_id, user.id)
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    if body.domain:
        org.domain = body.domain.strip().lower()
    if not org.domain:
        raise HTTPException(status_code=400, detail="No domain set for this workspace")
    org.domain_verified = True
    db.commit()
    log_event(db, event_type="DOMAIN_VERIFIED",
              message=f"Domain '{org.domain}' verified for org {org_id}",
              severity="info", user_id=user.id, extra={"org_id": org_id})
    return {"domain": org.domain, "verified": True}


# ── Policy Simulator (Phase 2) ────────────────────────────────────────────────

class SimulateRequest(BaseModel):
    new_device: bool = False
    new_country: bool = False
    anomaly: bool = False
    unusual_time: bool = False
    threat_intel: bool = False
    impossible_travel: bool = False


@router.post("/{org_id}/policy/simulate")
def simulate_policy(
    org_id: int,
    body: SimulateRequest,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """
    Test the workspace policy against a hypothetical login context BEFORE
    deploying. Returns the resulting trust score, the per-factor breakdown,
    and the action the policy would take (allow / step-up MFA / terminate).
    """
    _require_admin(db, org_id, user.id)
    s = _get_or_create(db, org_id)

    breakdown = []
    score = 100
    penalties = [
        (body.new_device, "New Device", 25),
        (body.new_country, "New Country", 35),
        (body.anomaly, "Anomalous Behavior", 20),
        (body.unusual_time, "Unusual Login Time", 10),
        (body.threat_intel, "Threat Intel Match", 35),
        (body.impossible_travel, "Impossible Travel", 30),
    ]
    for active, label, pen in penalties:
        if active:
            score -= pen
            breakdown.append({"factor": label, "penalty": -pen})
    score = max(0, min(100, score))

    require_mfa = bool(s.require_mfa)
    if score < s.block_threshold:
        action = "terminate"
    elif score <= s.mfa_threshold or require_mfa:
        action = "mfa"
    else:
        action = "allow"

    return {
        "trust_score": score,
        "action": action,
        "risk_level": "Low" if score > 75 else "Medium" if score >= 50 else "High",
        "breakdown": breakdown,
        "applied_policy": {
            "require_mfa": require_mfa,
            "mfa_threshold": s.mfa_threshold,
            "block_threshold": s.block_threshold,
        },
    }
