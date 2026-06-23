# routes/superadmin.py — Platform owner control plane (Phase 3).
#
# These endpoints are restricted to platform superadmins (User.is_superadmin).
#   GET  /api/v1/superadmin/metrics              — global platform metrics
#   GET  /api/v1/superadmin/orgs                 — list every tenant
#   POST /api/v1/superadmin/orgs/{id}/suspend    — kill switch (disable a tenant)
#   POST /api/v1/superadmin/orgs/{id}/reactivate — restore a suspended tenant
#   POST /api/v1/superadmin/impersonate/{org_id} — temp token to view as a tenant admin

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session
from typing import Optional

from app.config import settings
from app.database import get_db
from app.models.organization import Organization, OrgMembership
from app.models.user import User, ActiveSession, AuditLog
from app.models.risk_event import RiskEvent
from app.services.audit_logger import log_event
from app.utils.security import require_superadmin, create_access_token

router = APIRouter(prefix="/superadmin", tags=["Superadmin"])


class SuspendRequest(BaseModel):
    reason: Optional[str] = "Policy violation"


class PlatformSettingsUpdate(BaseModel):
    platform_name: Optional[str] = None
    support_email: Optional[str] = None
    allow_signups: Optional[bool] = None
    default_plan: Optional[str] = None
    maintenance_mode: Optional[bool] = None
    announcement: Optional[str] = None


# ── Global metrics ────────────────────────────────────────────────────────────

@router.get("/metrics")
def global_metrics(db: Session = Depends(get_db), _su: User = Depends(require_superadmin)):
    """Platform-wide metrics for the superadmin dashboard."""
    total_orgs   = db.query(Organization).count()
    active_orgs  = db.query(Organization).filter(Organization.is_suspended == False).count()
    suspended    = db.query(Organization).filter(Organization.is_suspended == True).count()
    total_users  = db.query(User).count()
    active_sess  = db.query(ActiveSession).filter(ActiveSession.is_active == True).count()

    # Subscription breakdown
    paying = db.query(Organization).filter(
        Organization.subscription_status == "active"
    ).count()

    by_tier = dict(
        db.query(Organization.plan_tier, func.count(Organization.id))
        .group_by(Organization.plan_tier).all()
    )

    # Crude MRR estimate from the plan catalogue
    from app.services.billing import PLANS
    mrr = 0
    for tier, count in by_tier.items():
        mrr += PLANS.get(tier, {}).get("price_monthly", 0) * count

    return {
        "organizations": {
            "total": total_orgs,
            "active": active_orgs,
            "suspended": suspended,
            "by_tier": by_tier,
        },
        "users": {"total": total_users, "active_sessions": active_sess},
        "subscriptions": {"active_paying": paying, "estimated_mrr_usd": mrr},
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


# ── Tenant listing ────────────────────────────────────────────────────────────

@router.get("/users")
def list_platform_users(db: Session = Depends(get_db), _su: User = Depends(require_superadmin)):
    """Platform-wide user directory (Super Admin only)."""
    users = db.query(User).order_by(User.created_at.desc()).limit(500).all()
    out = []
    for u in users:
        membership = db.query(OrgMembership).filter(OrgMembership.user_id == u.id).first()
        org = db.query(Organization).filter(Organization.id == membership.org_id).first() if membership else None
        out.append({
            "id": u.id, "username": u.username, "email": u.email,
            "role": u.role.value, "is_active": u.is_active,
            "is_superadmin": bool(getattr(u, "is_superadmin", False)),
            "is_quarantined": bool(getattr(u, "is_quarantined", False)),
            "org": org.name if org else None,
            "last_login": u.last_login.isoformat() if u.last_login else None,
        })
    return out


@router.post("/users/{user_id}/force-logout")
def force_logout_user(user_id: int, db: Session = Depends(get_db), su: User = Depends(require_superadmin)):
    """Globally revoke a user's sessions/JWTs (Super Admin)."""
    u = db.query(User).filter(User.id == user_id).first()
    if not u:
        raise HTTPException(status_code=404, detail="User not found")
    u.tokens_valid_after = datetime.now(timezone.utc)
    killed = 0
    for s in db.query(ActiveSession).filter(ActiveSession.user_id == user_id, ActiveSession.is_active == True).all():
        s.is_active = False; killed += 1
    db.commit()
    log_event(db, "PLATFORM_FORCE_LOGOUT", f"Superadmin {su.username} force-logged out user {user_id}",
              severity="critical", user_id=su.id, extra={"target": user_id})
    return {"message": "User sessions revoked.", "sessions_terminated": killed}


# ── Tenant listing ────────────────────────────────────────────────────────────

@router.get("/orgs")
def list_all_orgs(db: Session = Depends(get_db), _su: User = Depends(require_superadmin)):
    """List every organization on the platform with billing + status."""
    orgs = db.query(Organization).order_by(Organization.created_at.desc()).all()
    out = []
    for org in orgs:
        members = db.query(OrgMembership).filter(OrgMembership.org_id == org.id).count()
        owner = db.query(User).filter(User.id == org.owner_id).first()
        out.append({
            "id": org.id,
            "name": org.name,
            "slug": org.slug,
            "plan_tier": org.plan_tier,
            "subscription_status": org.subscription_status,
            "billing_provider": org.billing_provider,
            "is_suspended": org.is_suspended,
            "suspended_reason": org.suspended_reason,
            "members": members,
            "owner_email": owner.email if owner else None,
            "created_at": org.created_at.isoformat() if org.created_at else None,
        })
    return out


# ── Kill switch ───────────────────────────────────────────────────────────────

@router.post("/orgs/{org_id}/suspend")
def suspend_org(
    org_id: int,
    body: SuspendRequest,
    db: Session = Depends(get_db),
    su: User = Depends(require_superadmin),
):
    """
    Kill switch: suspend an abusive tenant.

    Marks the org suspended, deactivates every member's active session, and
    bumps each member's token revocation cutoff so issued JWTs stop working.
    """
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    org.is_suspended = True
    org.is_active = False
    org.suspended_reason = body.reason
    org.suspended_at = datetime.now(timezone.utc)

    member_ids = [m.user_id for m in db.query(OrgMembership).filter(
        OrgMembership.org_id == org_id
    ).all()]

    killed = 0
    now = datetime.now(timezone.utc)
    for uid in member_ids:
        user = db.query(User).filter(User.id == uid).first()
        if user:
            user.tokens_valid_after = now
        sessions = db.query(ActiveSession).filter(
            ActiveSession.user_id == uid,
            ActiveSession.is_active == True,
        ).all()
        for s in sessions:
            s.is_active = False
            killed += 1

    db.commit()

    log_event(
        db, event_type="TENANT_SUSPENDED",
        message=f"Org '{org.name}' suspended by superadmin '{su.username}': {body.reason}",
        severity="critical", user_id=su.id,
        extra={"org_id": org_id, "sessions_killed": killed},
    )

    return {
        "message": f"Organization '{org.name}' suspended.",
        "sessions_terminated": killed,
        "reason": body.reason,
    }


@router.post("/orgs/{org_id}/reactivate")
def reactivate_org(
    org_id: int,
    db: Session = Depends(get_db),
    su: User = Depends(require_superadmin),
):
    """Restore a suspended tenant."""
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    org.is_suspended = False
    org.is_active = True
    org.suspended_reason = None
    org.suspended_at = None
    db.commit()

    log_event(
        db, event_type="TENANT_REACTIVATED",
        message=f"Org '{org.name}' reactivated by superadmin '{su.username}'",
        severity="warning", user_id=su.id, extra={"org_id": org_id},
    )
    return {"message": f"Organization '{org.name}' reactivated."}


# ── Impersonation ─────────────────────────────────────────────────────────────

@router.post("/impersonate/{org_id}")
def impersonate(
    org_id: int,
    db: Session = Depends(get_db),
    su: User = Depends(require_superadmin),
):
    """
    Generate a short-lived (15 min) token that lets the superadmin view the
    platform exactly as the tenant's owner/admin would, for customer support.

    The token carries an `impersonated_by` claim so every action is attributable.
    """
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    # Find an owner/admin to impersonate
    membership = db.query(OrgMembership).filter(
        OrgMembership.org_id == org_id,
        OrgMembership.role.in_(["owner", "admin"]),
    ).first()
    if not membership:
        raise HTTPException(status_code=404, detail="No admin found for this organization")

    target = db.query(User).filter(User.id == membership.user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="Target user not found")

    token = create_access_token(
        {
            "sub": target.username,
            "impersonated_by": su.username,
            "impersonation": True,
            "org_id": org_id,
        },
        expires_delta=timedelta(minutes=15),
    )

    log_event(
        db, event_type="IMPERSONATION_STARTED",
        message=f"Superadmin '{su.username}' impersonating '{target.username}' in org '{org.name}'",
        severity="critical", user_id=su.id,
        extra={"org_id": org_id, "target_user_id": target.id},
    )

    return {
        "access_token": token,
        "token_type": "bearer",
        "impersonating": target.username,
        "org_id": org_id,
        "expires_in": 900,
        "warning": "This token expires in 15 minutes and all actions are audit-logged.",
    }


# ── Tenant Detail (Phase 0) ───────────────────────────────────────────────────

@router.get("/orgs/{org_id}")
def tenant_detail(org_id: int, db: Session = Depends(get_db), _su: User = Depends(require_superadmin)):
    """Full detail for a single tenant."""
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    member_ids = [m.user_id for m in db.query(OrgMembership).filter(OrgMembership.org_id == org_id).all()]
    owner = db.query(User).filter(User.id == org.owner_id).first()
    sessions = db.query(ActiveSession).filter(ActiveSession.user_id.in_(member_ids)).count() if member_ids else 0
    incidents = db.query(RiskEvent).filter(RiskEvent.user_id.in_(member_ids)).count() if member_ids else 0
    return {
        "id": org.id, "name": org.name, "slug": org.slug, "domain": org.domain,
        "domain_verified": bool(org.domain_verified),
        "plan_tier": org.plan_tier, "subscription_status": org.subscription_status,
        "billing_provider": org.billing_provider, "is_suspended": org.is_suspended,
        "suspended_reason": org.suspended_reason,
        "owner": {"username": owner.username, "email": owner.email} if owner else None,
        "usage": {"members": len(member_ids), "sessions": sessions, "incidents": incidents,
                  "mau_limit": org.mau_limit, "api_limit": org.api_limit},
        "created_at": org.created_at.isoformat() if org.created_at else None,
    }


# ── Platform Settings (Phase 0) ───────────────────────────────────────────────

def _get_platform_settings(db: Session):
    from app.models.platform import PlatformSettings
    s = db.query(PlatformSettings).first()
    if not s:
        s = PlatformSettings()
        db.add(s); db.commit(); db.refresh(s)
    return s


@router.get("/settings")
def get_platform_settings(db: Session = Depends(get_db), _su: User = Depends(require_superadmin)):
    s = _get_platform_settings(db)
    return {
        "platform_name": s.platform_name, "support_email": s.support_email,
        "allow_signups": s.allow_signups, "default_plan": s.default_plan,
        "maintenance_mode": s.maintenance_mode, "announcement": s.announcement,
    }


@router.put("/settings")
def update_platform_settings(body: PlatformSettingsUpdate, db: Session = Depends(get_db),
                             su: User = Depends(require_superadmin)):
    s = _get_platform_settings(db)
    for field, value in body.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(s, field, value)
    db.commit()
    log_event(db, "PLATFORM_SETTINGS_UPDATED", f"Platform settings updated by {su.username}",
              severity="warning", user_id=su.id)
    return {"message": "Platform settings updated."}


# ── Sales leads (Phase 0) ─────────────────────────────────────────────────────

@router.get("/leads")
def list_leads(db: Session = Depends(get_db), _su: User = Depends(require_superadmin)):
    from app.models.platform import ContactLead
    leads = db.query(ContactLead).order_by(ContactLead.created_at.desc()).limit(200).all()
    return [
        {"id": l.id, "name": l.name, "email": l.email, "company": l.company,
         "message": l.message, "status": l.status,
         "created_at": l.created_at.isoformat() if l.created_at else None}
        for l in leads
    ]
