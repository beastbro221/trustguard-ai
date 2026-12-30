"""Role management and the session explorer."""
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.organization import OrgMembership
from app.models.revoked_token import RevokedToken
from app.models.user import ActiveSession, AuditLog, User, UserRole
from app.routes.mvp import _visible_user_ids
from app.utils.security import require_role

router = APIRouter(prefix="/access", tags=["Access"])
_admin = Depends(require_role(UserRole.admin))
_lead = Depends(require_role(UserRole.admin, UserRole.analyst))


class RoleIn(BaseModel):
    role: Literal["user", "analyst", "admin"]


def _my_orgs(db, actor) -> list:
    return [m.org_id for m in db.query(OrgMembership).filter(
        OrgMembership.user_id == actor.id, OrgMembership.role.in_(["owner", "admin"]))]


@router.get("/members")
def members(db: Session = Depends(get_db), actor: User = _admin):
    rows = (db.query(User, OrgMembership.role).join(OrgMembership, OrgMembership.user_id == User.id)
            .filter(OrgMembership.org_id.in_(_my_orgs(db, actor))).order_by(User.username))
    return [{"id": u.id, "username": u.username, "role": u.role.value,
             "locked": org_role == "owner" or u.id == actor.id or bool(u.is_superadmin)}
            for u, org_role in rows]


@router.put("/members/{user_id}")
def set_role(user_id: int, body: RoleIn, db: Session = Depends(get_db), actor: User = _admin):
    mine = set(_my_orgs(db, actor))
    theirs = db.query(OrgMembership).filter(OrgMembership.user_id == user_id).all()
    # The role applies everywhere, so the person must belong only to workspaces you run.
    if not theirs or not {m.org_id for m in theirs} <= mine:
        raise HTTPException(404, "Member not found")
    user = db.get(User, user_id)
    if user.id == actor.id or user.is_superadmin or any(m.role == "owner" for m in theirs):
        raise HTTPException(403, "This person's role cannot be changed here.")
    user.role = UserRole(body.role)
    for m in theirs:
        m.role = "admin" if body.role == "admin" else "member"
    user.tokens_valid_after = datetime.now(timezone.utc) + timedelta(seconds=1)   # sign in again
    db.add(AuditLog(user_id=user.id, event_type="ROLE_CHANGED", severity="warning",
                    message=f"{actor.username} set the role of {user.username} to {body.role}"))
    db.commit()
    return {"message": "Saved"}


@router.get("/sessions")
def sessions(db: Session = Depends(get_db), actor: User = _lead):
    rows = (db.query(ActiveSession, User.username).join(User, User.id == ActiveSession.user_id)
            .filter(ActiveSession.user_id.in_(_visible_user_ids(db, actor)))
            .order_by(ActiveSession.id.desc()).limit(200))
    return [{"id": s.id, "username": name, "device": s.device, "country": s.country, "ip": s.ip_address,
             "trust_score": s.trust_score, "active": bool(s.is_active), "mine": s.user_id == actor.id}
            for s, name in rows]


@router.post("/sessions/{session_id}/end")
def end_session(session_id: int, db: Session = Depends(get_db), actor: User = _lead):
    row = db.get(ActiveSession, session_id)
    if not row or row.user_id not in _visible_user_ids(db, actor):
        raise HTTPException(404, "Session not found")
    if row.user_id == actor.id:
        raise HTTPException(400, "Use Sign out to end your own session.")
    if row.token_jti:
        if not db.query(RevokedToken).filter(RevokedToken.jti == row.token_jti).first():
            expires = datetime.now(timezone.utc) + timedelta(days=2)
            db.add(RevokedToken(jti=row.token_jti, expires_at=expires))
    else:                                       # older session: end all of this person's
        db.get(User, row.user_id).tokens_valid_after = datetime.now(timezone.utc) + timedelta(seconds=1)
    row.is_active = False
    db.add(AuditLog(user_id=row.user_id, event_type="SESSION_ENDED", severity="warning",
                    message=f"{actor.username} ended a session"))
    db.commit()
    return {"message": "Session ended"}
