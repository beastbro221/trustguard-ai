# routes/orgs.py — Organization management routes.
#
# Now with email-based invites using time-expiring JWT tokens.

import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import Optional

from app.database import get_db
from app.models.organization import Organization, OrgMembership, OrgUsageLog
from app.models.user import User, ActiveSession
from app.services.billing import get_plan, check_mau_limit, get_usage_summary
from app.services.email_service import send_invite_email, decode_email_token
from app.services.audit_logger import log_event
from app.utils.passwords import check_password
from app.utils.security import get_current_user, hash_password

router = APIRouter(prefix="/orgs", tags=["Organizations"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class CreateOrgRequest(BaseModel):
    name: str
    slug: Optional[str] = None


class InviteRequest(BaseModel):
    email: str
    role: str = "member"


class AcceptInviteRequest(BaseModel):
    token: str
    username: Optional[str] = None    # Required if user doesn't exist
    password: Optional[str] = None    # Required if user doesn't exist


# ── Helpers ───────────────────────────────────────────────────────────────────

def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug[:100]


def _require_org_admin(db: Session, org_id: int, user_id: int) -> OrgMembership:
    """Verify user is owner or admin of the organization."""
    membership = db.query(OrgMembership).filter(
        OrgMembership.org_id == org_id,
        OrgMembership.user_id == user_id,
    ).first()
    if not membership or membership.role not in ("owner", "admin"):
        raise HTTPException(status_code=403, detail="Organization admin access required")
    return membership


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("")
def create_org(
    body: CreateOrgRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Create a new organization."""
    slug = body.slug or _slugify(body.name)

    if db.query(Organization).filter(Organization.slug == slug).first():
        raise HTTPException(status_code=409, detail=f"Slug '{slug}' already taken")

    org = Organization(
        name=body.name,
        slug=slug,
        owner_id=current_user.id,
    )
    db.add(org)
    db.flush()

    # Auto-add creator as owner
    db.add(OrgMembership(
        user_id=current_user.id,
        org_id=org.id,
        role="owner",
    ))
    db.commit()
    db.refresh(org)

    return {
        "id": org.id,
        "name": org.name,
        "slug": org.slug,
        "plan_tier": org.plan_tier,
        "created_at": org.created_at.isoformat(),
    }


@router.get("")
def list_orgs(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """List organizations the current user belongs to."""
    memberships = db.query(OrgMembership).filter(
        OrgMembership.user_id == current_user.id
    ).all()

    orgs = []
    for m in memberships:
        org = db.query(Organization).filter(Organization.id == m.org_id).first()
        if org:
            orgs.append({
                "id": org.id,
                "name": org.name,
                "slug": org.slug,
                "plan_tier": org.plan_tier,
                "role": m.role,
                "mau_limit": org.mau_limit,
                "is_active": org.is_active,
                "subscription_status": org.subscription_status,
                "created_at": org.created_at.isoformat(),
            })
    return orgs


@router.get("/{org_id}")
def get_org(
    org_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Get organization details."""
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    membership = db.query(OrgMembership).filter(
        OrgMembership.org_id == org_id,
        OrgMembership.user_id == current_user.id,
    ).first()
    if not membership:
        raise HTTPException(status_code=403, detail="Not a member of this organization")

    plan = get_plan(org.plan_tier)
    usage = get_usage_summary(org.id, db)
    mau_status = check_mau_limit(usage["mau_estimate"], org.plan_tier)

    member_count = db.query(OrgMembership).filter(OrgMembership.org_id == org_id).count()

    return {
        "id": org.id,
        "name": org.name,
        "slug": org.slug,
        "plan_tier": org.plan_tier,
        "plan": plan,
        "usage": usage,
        "mau_status": mau_status,
        "member_count": member_count,
        "your_role": membership.role,
        "subscription_status": org.subscription_status,
        "created_at": org.created_at.isoformat(),
    }


@router.get("/{org_id}/members")
def list_members(
    org_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """List members of an organization."""
    # Verify user is a member
    membership = db.query(OrgMembership).filter(
        OrgMembership.org_id == org_id,
        OrgMembership.user_id == current_user.id,
    ).first()
    if not membership:
        raise HTTPException(status_code=403, detail="Not a member")

    memberships = db.query(OrgMembership).filter(OrgMembership.org_id == org_id).all()

    members = []
    for m in memberships:
        user = db.query(User).filter(User.id == m.user_id).first()
        if user:
            members.append({
                "user_id": user.id,
                "username": user.username,
                "email": user.email,
                "role": m.role,
                "joined_at": m.joined_at.isoformat(),
            })
    return members


@router.post("/{org_id}/invite")
def invite_member(
    org_id: int,
    body: InviteRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """
    Invite a user to the organization by email.
    
    Sends a time-expiring JWT invite link (72h). The invitee can either:
    - Accept with an existing account
    - Create a new account via the invite link
    """
    _require_org_admin(db, org_id, current_user.id)

    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    # Check if user already a member (by email)
    existing_user = db.query(User).filter(User.email == body.email).first()
    if existing_user:
        existing_membership = db.query(OrgMembership).filter(
            OrgMembership.org_id == org_id,
            OrgMembership.user_id == existing_user.id,
        ).first()
        if existing_membership:
            raise HTTPException(status_code=409, detail="User is already a member")

    # Send invite email with JWT token
    token = send_invite_email(
        to=body.email,
        org_id=org.id,
        org_name=org.name,
        inviter_name=current_user.username,
        role=body.role if body.role in ("admin", "member") else "member",
    )

    if not token:
        raise HTTPException(status_code=500, detail="Failed to send invite email")

    return {
        "message": f"Invitation sent to {body.email}",
        "role": body.role,
        "expires_in": "72 hours",
    }


@router.post("/accept-invite")
def accept_invite(
    body: AcceptInviteRequest,
    db: Session = Depends(get_db),
):
    """
    Accept an organization invite.
    
    If the user already has an account, they just need the token.
    If not, they must provide username and password to create one.
    """
    try:
        claims = decode_email_token(body.token)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid or expired invite link.")

    if claims.get("type") != "org_invite":
        raise HTTPException(status_code=400, detail="Invalid token type.")

    email = claims.get("email")
    org_name = claims.get("org_name")
    org_id = claims.get("org_id")
    role = claims.get("role", "member")

    # Find the org by ID (the name in the token is display-only).
    # Tokens without an org_id are from before this fix and are rejected.
    if not org_id:
        raise HTTPException(status_code=400, detail="Invite token is missing org_id — please request a new invite.")
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization no longer exists.")

    # Find or create the user
    user = db.query(User).filter(User.email == email).first()

    if not user:
        # New user — must provide username and password
        if not body.username or not body.password:
            raise HTTPException(
                status_code=400,
                detail="New user: username and password are required.",
            )

        # Check username isn't taken
        if db.query(User).filter(User.username == body.username).first():
            raise HTTPException(status_code=409, detail="Username already taken.")

        check_password(body.password, body.username or "")
        user = User(
            username=body.username,
            email=email,
                        hashed_password=hash_password(body.password),
            email_verified=True,  # Invited users are pre-verified
        )
        db.add(user)
        db.flush()

    # Check if already a member
    existing = db.query(OrgMembership).filter(
        OrgMembership.org_id == org.id,
        OrgMembership.user_id == user.id,
    ).first()
    if existing:
        return {"message": "You are already a member of this organization."}

    # Add to org
    db.add(OrgMembership(
        user_id=user.id,
        org_id=org.id,
        role=role,
    ))
    db.commit()

    return {
        "message": f"Welcome to {org_name}! You've joined as {role}.",
        "org_id": org.id,
        "username": user.username,
    }


@router.get("/{org_id}/usage")
def get_usage(
    org_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Get usage statistics for the organization."""
    _require_org_admin(db, org_id, current_user.id)
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    usage = get_usage_summary(org.id, db)
    mau_status = check_mau_limit(usage["mau_estimate"], org.plan_tier)
    plan = get_plan(org.plan_tier)

    return {
        "usage": usage,
        "mau_status": mau_status,
        "plan": plan,
    }


# ── Phase 1: Offboarding ──────────────────────────────────────────────────────

@router.delete("/{org_id}/members/{user_id}")
def remove_member(
    org_id: int,
    user_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """
    Offboard a member (Phase 1).

    This is a hard, immediate revocation:
      1. Removes the user's OrgMembership.
      2. Bumps the user's `tokens_valid_after` cutoff — every JWT issued before
         now is rejected on its next request (instant logout everywhere).
      3. Deactivates all of the user's ActiveSession rows.
      4. Writes an immutable audit log entry.
    """
    _require_org_admin(db, org_id, current_user.id)

    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    membership = db.query(OrgMembership).filter(
        OrgMembership.org_id == org_id,
        OrgMembership.user_id == user_id,
    ).first()
    if not membership:
        raise HTTPException(status_code=404, detail="User is not a member of this organization")

    # The org owner cannot be removed
    if membership.role == "owner" or org.owner_id == user_id:
        raise HTTPException(status_code=400, detail="Cannot remove the organization owner")

    # Prevent self-removal of the last admin in an awkward state
    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="Use a different admin to offboard yourself")

    target = db.query(User).filter(User.id == user_id).first()

    # 1. Remove membership
    db.delete(membership)

    # 2 + 3. Revoke all JWTs and kill active sessions if user belongs to no other org
    remaining = db.query(OrgMembership).filter(OrgMembership.user_id == user_id).count()
    killed_sessions = 0
    if target:
        target.tokens_valid_after = datetime.now(timezone.utc)  # instant JWT revocation
        sessions = db.query(ActiveSession).filter(
            ActiveSession.user_id == user_id,
            ActiveSession.is_active == True,
        ).all()
        for s in sessions:
            s.is_active = False
            killed_sessions += 1
        # If this was their only org, disable the account entirely
        if remaining == 0:
            target.is_active = False

    db.commit()

    # 4. Audit trail
    log_event(
        db,
        event_type="MEMBER_OFFBOARDED",
        message=f"User {user_id} offboarded from org '{org.name}' by '{current_user.username}'",
        severity="warning",
        user_id=current_user.id,
        extra={
            "org_id": org_id,
            "removed_user_id": user_id,
            "sessions_killed": killed_sessions,
            "account_disabled": remaining == 0,
        },
    )

    return {
        "message": f"Member {user_id} offboarded from {org.name}.",
        "sessions_terminated": killed_sessions,
        "tokens_revoked": True,
        "account_disabled": remaining == 0,
    }


# ── Phase 6: Account Closure + GDPR Data Nuke ─────────────────────────────────

class CloseAccountRequest(BaseModel):
    confirm_slug: str   # user must type the org slug to confirm


@router.post("/{org_id}/close")
def close_account(
    org_id: int,
    body: CloseAccountRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """
    Close a tenant account and irreversibly erase all of its data (GDPR Art. 17).

    Only the organization owner may do this. The caller must echo the org slug to
    confirm. The deletion runs via the GDPR Celery worker when available, otherwise
    synchronously. This wipes telemetry, device fingerprints, biometrics, configs,
    audit logs, MFA, and the org itself.
    """
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    if org.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the organization owner can close the account")

    if body.confirm_slug != org.slug:
        raise HTTPException(status_code=400, detail="Confirmation slug does not match")

    org_name = org.name  # capture before the row is erased

    # Audit the request before the data disappears
    log_event(
        db, event_type="ACCOUNT_CLOSURE_REQUESTED",
        message=f"Owner '{current_user.username}' requested GDPR erasure of org '{org_name}'",
        severity="critical", user_id=current_user.id, extra={"org_id": org_id},
    )

    # Try the Celery worker; fall back to synchronous purge
    scheduled = False
    try:
        from app.tasks.gdpr_tasks import nuke_tenant
        if hasattr(nuke_tenant, "delay"):
            nuke_tenant.delay(org_id)
            scheduled = True
        else:
            raise RuntimeError("celery unavailable")
    except Exception:
        from app.tasks.gdpr_tasks import purge_tenant_data
        purge_tenant_data(org_id)

    return {
        "message": f"Account '{org_name}' closure initiated. All tenant data is being erased.",
        "mode": "async" if scheduled else "synchronous",
        "irreversible": True,
    }


# ── Admin: create a member account directly ───────────────────────────────────

class CreateMemberRequest(BaseModel):
    username: str
    email: str
    password: str
    role: str = "member"          # member | admin
    user_role: Optional[str] = "user"   # user | analyst | admin (platform role)


@router.post("/{org_id}/members")
def create_member(
    org_id: int,
    body: CreateMemberRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """
    Admin creates a workspace member account directly (no invite round-trip).

    Sets the platform role (user/analyst/admin) and the workspace membership role.
    """
    from app.models.user import UserRole
    _require_org_admin(db, org_id, current_user.id)
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    if db.query(User).filter((User.username == body.username) | (User.email == body.email)).first():
        raise HTTPException(status_code=409, detail="Username or email already taken")

    role_map = {"user": UserRole.user, "analyst": UserRole.analyst, "admin": UserRole.admin}
    check_password(body.password, body.username or "")
    user = User(
        username=body.username, email=body.email,
                hashed_password=hash_password(body.password),
        role=role_map.get(body.user_role, UserRole.user),
        is_active=True, email_verified=True,
    )
    db.add(user)
    db.flush()
    db.add(OrgMembership(user_id=user.id, org_id=org_id,
                         role=body.role if body.role in ("admin", "member") else "member"))
    log_event(db, event_type="MEMBER_CREATED",
              message=f"Admin '{current_user.username}' created member '{body.username}' ({body.user_role})",
              severity="info", user_id=current_user.id, extra={"org_id": org_id, "new_user_id": user.id})
    db.commit()
    return {
        "message": f"Member '{body.username}' created.",
        "user_id": user.id, "username": user.username,
        "role": user.role.value, "workspace_role": body.role,
    }
