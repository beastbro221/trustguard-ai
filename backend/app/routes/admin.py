# routes/admin.py — SOC/Admin endpoints: sessions, high-risk users, audit logs.
# All endpoints require admin or analyst role.
# TENANT ISOLATION: every query is scoped to the users who belong to the same
# organization as the calling user. Superadmins see the whole platform.

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session
from typing import List, Optional

from app.database import get_db
from app.models.user import ActiveSession, AuditLog, User, UserRole
from app.models.organization import OrgMembership
from app.services.audit_logger import EventType, log_event
from app.utils.security import get_current_user, require_role

router = APIRouter(prefix="/admin", tags=["Admin / SOC"])

# Both admin and analyst can read; only admin can write (enforce per endpoint)
_read_access  = Depends(require_role(UserRole.admin, UserRole.analyst))
_admin_only   = Depends(require_role(UserRole.admin))


# ── Tenant-scoped user IDs ────────────────────────────────────────────────────

def _visible_user_ids(db: Session, current_user: User) -> Optional[List[int]]:
    """
    Return the set of user IDs the caller is allowed to inspect.

    Superadmins see the whole platform (returns None → no extra filter).
    Everyone else sees only the members of their own organization.
    If the user has no org membership, they see only themselves.
    """
    if getattr(current_user, "is_superadmin", False):
        return None  # unrestricted

    memberships = db.query(OrgMembership.org_id).filter(
        OrgMembership.user_id == current_user.id
    ).all()
    org_ids = [m.org_id for m in memberships]
    if not org_ids:
        return [current_user.id]

    peer_rows = db.query(OrgMembership.user_id).filter(
        OrgMembership.org_id.in_(org_ids)
    ).distinct().all()
    return [r.user_id for r in peer_rows]


# ── Schemas ───────────────────────────────────────────────────────────────────

class SessionOut(BaseModel):
    id:            int
    username:      str
    role:          str
    trust_score:   float
    risk_level:    str
    ip_address:    Optional[str]
    anomaly_count: int
    created_at:    str

    class Config:
        from_attributes = True


class UserOut(BaseModel):
    id:             int
    username:       str
    email:          str
    role:           str
    is_active:      bool
    failed_attempts: int
    last_login:     Optional[str]

    class Config:
        from_attributes = True


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/sessions")
def get_active_sessions(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin, UserRole.analyst)),
):
    """Return active sessions visible to the caller (scoped to their org)."""
    uid_filter = _visible_user_ids(db, current_user)
    q = (
        db.query(ActiveSession, User)
        .join(User, ActiveSession.user_id == User.id)
        .filter(ActiveSession.is_active == True)
    )
    if uid_filter is not None:
        q = q.filter(ActiveSession.user_id.in_(uid_filter))
    rows = q.order_by(ActiveSession.trust_score.asc()).all()
    return [
        {
            "id":            s.id,
            "username":      u.username,
            "role":          u.role.value,
            "trust_score":   round(s.trust_score, 1),
            "risk_level":    s.risk_level,
            "ip_address":    s.ip_address,
            "anomaly_count": s.anomaly_count,
            "created_at":    s.created_at.isoformat() if s.created_at else None,
        }
        for s, u in rows
    ]


@router.get("/high-risk")
def get_high_risk_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin, UserRole.analyst)),
):
    """Return sessions scoring below 50, scoped to the caller's org."""
    uid_filter = _visible_user_ids(db, current_user)
    q = (
        db.query(ActiveSession, User)
        .join(User, ActiveSession.user_id == User.id)
        .filter(ActiveSession.is_active == True, ActiveSession.trust_score < 50)
    )
    if uid_filter is not None:
        q = q.filter(ActiveSession.user_id.in_(uid_filter))
    rows = q.order_by(ActiveSession.trust_score.asc()).all()
    return [
        {
            "session_id":    s.id,
            "username":      u.username,
            "role":          u.role.value,
            "trust_score":   round(s.trust_score, 1),
            "risk_level":    s.risk_level,
            "anomaly_count": s.anomaly_count,
            "ip_address":    s.ip_address,
        }
        for s, u in rows
    ]


@router.post("/sessions/{session_id}/terminate")
def force_terminate_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_role(UserRole.admin)),
):
    """Admin force-logout: immediately deactivate a session within the caller's org."""
    uid_filter = _visible_user_ids(db, current_admin)

    q = db.query(ActiveSession).filter(
        ActiveSession.id == session_id,
        ActiveSession.is_active == True,
    )
    if uid_filter is not None:
        q = q.filter(ActiveSession.user_id.in_(uid_filter))
    session = q.first()

    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                            detail="Active session not found")

    session.is_active = False

    # Also bump tokens_valid_after so the JWT itself stops working immediately.
    from datetime import datetime, timezone as _tz
    target_user = db.query(User).filter(User.id == session.user_id).first()
    if target_user:
        target_user.tokens_valid_after = datetime.now(_tz.utc)

    db.commit()

    log_event(db, EventType.ADMIN_FORCE_LOGOUT,
              f"Session {session_id} force-terminated by admin '{current_admin.username}'",
              severity="warning", user_id=current_admin.id,
              extra={"terminated_session": session_id, "user_id": session.user_id})

    return {"message": f"Session {session_id} terminated"}


@router.get("/users")
def list_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin, UserRole.analyst)),
):
    """List users visible to the caller (scoped to their org)."""
    uid_filter = _visible_user_ids(db, current_user)
    q = db.query(User).order_by(User.created_at.desc())
    if uid_filter is not None:
        q = q.filter(User.id.in_(uid_filter))
    users = q.all()
    return [
        {
            "id":              u.id,
            "username":        u.username,
            "email":           u.email,
            "role":            u.role.value,
            "is_active":       u.is_active,
            "failed_attempts": u.failed_attempts,
            "last_login":      u.last_login.isoformat() if u.last_login else None,
        }
        for u in users
    ]


@router.get("/audit-logs")
def get_audit_logs(
    limit:    int = 50,
    severity: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin, UserRole.analyst)),
):
    """Fetch audit log entries scoped to the caller's org."""
    uid_filter = _visible_user_ids(db, current_user)
    query = db.query(AuditLog).order_by(AuditLog.created_at.desc())
    if uid_filter is not None:
        query = query.filter(AuditLog.user_id.in_(uid_filter))
    if severity:
        query = query.filter(AuditLog.severity == severity)
    logs = query.limit(limit).all()

    return [
        {
            "id":         l.id,
            "event_type": l.event_type,
            "severity":   l.severity,
            "message":    l.message,
            "ip_address": l.ip_address,
            "user_id":    l.user_id,
            "created_at": l.created_at.isoformat() if l.created_at else None,
        }
        for l in logs
    ]


@router.get("/analytics")
def get_analytics(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin, UserRole.analyst)),
):
    """Summary metrics for the SOC analytics panel, scoped to the caller's org."""
    uid_filter = _visible_user_ids(db, current_user)

    base_session = db.query(ActiveSession).filter(ActiveSession.is_active == True)
    base_log     = db.query(AuditLog)
    if uid_filter is not None:
        base_session = base_session.filter(ActiveSession.user_id.in_(uid_filter))
        base_log     = base_log.filter(AuditLog.user_id.in_(uid_filter))

    total_sessions = base_session.count()
    high_risk      = base_session.filter(ActiveSession.trust_score < 50).count()
    avg_score_row  = db.query(func.avg(ActiveSession.trust_score)).filter(
        ActiveSession.is_active == True,
        *([ActiveSession.user_id.in_(uid_filter)] if uid_filter is not None else [])
    ).scalar()
    total_anomalies = base_log.filter(
        AuditLog.event_type == EventType.ANOMALY_DETECTED
    ).count()
    recent_events = base_log.order_by(AuditLog.created_at.desc()).limit(5).all()

    return {
        "active_sessions":  total_sessions,
        "high_risk_count":  high_risk,
        "avg_trust_score":  round(avg_score_row or 0, 1),
        "total_anomalies":  total_anomalies,
        "recent_events":    [
            {
                "event_type": e.event_type,
                "severity":   e.severity,
                "message":    e.message,
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in recent_events
        ],
    }