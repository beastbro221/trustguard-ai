# routes/orgs.py — Organization management routes.

import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import Optional

from app.database import get_db
from app.models.organization import Organization, OrgMembership, OrgUsageLog
from app.services.billing import get_plan, check_mau_limit, get_usage_summary
from app.utils.security import get_current_user

router = APIRouter(prefix="/orgs", tags=["Organizations"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class CreateOrgRequest(BaseModel):
    name: str
    slug: Optional[str] = None


class InviteRequest(BaseModel):
    username: str
    role: str = "member"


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

    from app.models.user import User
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
    """Invite a user to the organization."""
    _require_org_admin(db, org_id, current_user.id)

    from app.models.user import User
    user = db.query(User).filter(User.username == body.username).first()
    if not user:
        raise HTTPException(status_code=404, detail=f"User '{body.username}' not found")

    existing = db.query(OrgMembership).filter(
        OrgMembership.org_id == org_id,
        OrgMembership.user_id == user.id,
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail="User is already a member")

    db.add(OrgMembership(
        user_id=user.id,
        org_id=org_id,
        role=body.role if body.role in ("admin", "member") else "member",
    ))
    db.commit()

    return {"message": f"User '{body.username}' added as {body.role}"}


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
