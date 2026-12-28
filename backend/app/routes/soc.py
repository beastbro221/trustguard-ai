# routes/soc.py — SOC / Analyst Control Plane.
#
# Analysts (and admins) get workspace-wide threat monitoring + tactical
# mitigation. No billing or configuration — pure security operations.
#
#   GET  /api/v1/soc/feed                       — live risk event/session feed
#   GET  /api/v1/soc/distribution               — trust-band histogram
#   POST /api/v1/soc/users/{id}/force-mfa        — force re-auth / step-up
#   POST /api/v1/soc/users/{id}/quarantine       — isolate identity (low-trust sandbox)
#   POST /api/v1/soc/users/{id}/release          — lift quarantine
#   POST /api/v1/soc/incidents/{id}/false-positive — feed back to ML baseline

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User, UserRole, ActiveSession, AuditLog
from app.models.risk_event import RiskEvent
from app.models.work_schedule import WorkSchedule
from app.services.work_schedule import zone
from app.services.audit_logger import log_event
from app.utils.security import require_role
from app.routes.mvp import _visible_user_ids

router = APIRouter(prefix="/soc", tags=["SOC / Analyst"])

_soc = Depends(require_role(UserRole.admin, UserRole.analyst))


def _ensure_in_workspace(db: Session, actor: User, user_id: int) -> User:
    if user_id not in _visible_user_ids(db, actor):
        raise HTTPException(status_code=404, detail="User not in your workspace")
    u = db.query(User).filter(User.id == user_id).first()
    if not u:
        raise HTTPException(status_code=404, detail="User not found")
    return u


@router.get("/feed")
def risk_feed(db: Session = Depends(get_db), actor: User = _soc):
    """Live risk feed — recent sessions across the workspace, riskiest first."""
    visible = _visible_user_ids(db, actor)
    rows = (
        db.query(ActiveSession, User)
        .join(User, ActiveSession.user_id == User.id)
        .filter(ActiveSession.user_id.in_(visible))
        .order_by(ActiveSession.created_at.desc())
        .limit(100)
        .all()
    )
    out = []
    for s, u in rows:
        out.append({
            "session_id": s.id, "user_id": u.id, "username": u.username, "trust_score": int(s.trust_score),
            "risk_level": s.risk_level, "device": s.device, "country": s.country,
            "ip_address": s.ip_address, "anomaly_score": round(s.anomaly_score or 0, 3),
            "quarantined": bool(getattr(u, "is_quarantined", False)),
            "created_at": s.created_at.isoformat() if s.created_at else None,
        })
    return out


@router.get("/distribution")
def trust_distribution(db: Session = Depends(get_db), actor: User = _soc):
    """Histogram of the workforce trust posture into color-coded bands."""
    visible = _visible_user_ids(db, actor)
    # Latest session per user
    bands = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    for uid in visible:
        s = (db.query(ActiveSession).filter(ActiveSession.user_id == uid)
             .order_by(ActiveSession.created_at.desc()).first())
        score = int(s.trust_score) if s else 100
        if score < 30: bands["critical"] += 1
        elif score < 50: bands["high"] += 1
        elif score < 80: bands["medium"] += 1
        else: bands["low"] += 1
    return {
        "bands": [
            {"id": "low", "label": "Low Risk (80-100)", "color": "#00e5a0", "count": bands["low"]},
            {"id": "medium", "label": "Medium Risk (50-79)", "color": "#ffb020", "count": bands["medium"]},
            {"id": "high", "label": "High Risk (30-49)", "color": "#ff7a1a", "count": bands["high"]},
            {"id": "critical", "label": "Critical (0-29)", "color": "#ff2d55", "count": bands["critical"]},
        ],
        "total": sum(bands.values()),
    }


@router.post("/users/{user_id}/force-mfa")
def force_mfa(user_id: int, db: Session = Depends(get_db), actor: User = _soc):
    """Force step-up: terminate the target's sessions so they must re-authenticate."""
    if user_id == actor.id:
        raise HTTPException(status_code=400, detail="You cannot do this to your own account.")
    u = _ensure_in_workspace(db, actor, user_id)
    killed = 0
    for s in db.query(ActiveSession).filter(ActiveSession.user_id == u.id, ActiveSession.is_active == True).all():
        s.is_active = False; killed += 1
    u.tokens_valid_after = datetime.now(timezone.utc)
    db.add(AuditLog(user_id=actor.id, event_type="MFA_TRIGGERED", severity="warning",
                    message=f"Analyst {actor.username} forced step-up MFA on {u.username}"))
    db.commit()
    return {"message": f"Step-up MFA forced on {u.username}.", "sessions_terminated": killed}


@router.post("/users/{user_id}/quarantine")
def quarantine(user_id: int, db: Session = Depends(get_db), actor: User = _soc):
    """Isolate an identity into a low-trust sandbox and drop active sessions."""
    if user_id == actor.id:
        raise HTTPException(status_code=400, detail="You cannot do this to your own account.")
    u = _ensure_in_workspace(db, actor, user_id)
    u.is_quarantined = True
    killed = 0
    for s in db.query(ActiveSession).filter(ActiveSession.user_id == u.id, ActiveSession.is_active == True).all():
        s.is_active = False; killed += 1
    u.tokens_valid_after = datetime.now(timezone.utc)
    log_event(db, "USER_QUARANTINED", f"{actor.username} quarantined {u.username}",
              severity="critical", user_id=actor.id, extra={"target": u.id})
    db.commit()
    return {"message": f"{u.username} quarantined.", "sessions_terminated": killed}


@router.post("/users/{user_id}/release")
def release(user_id: int, db: Session = Depends(get_db), actor: User = _soc):
    """Lift quarantine."""
    u = _ensure_in_workspace(db, actor, user_id)
    u.is_quarantined = False
    log_event(db, "USER_RELEASED", f"{actor.username} released {u.username} from quarantine",
              severity="warning", user_id=actor.id, extra={"target": u.id})
    db.commit()
    return {"message": f"{u.username} released from quarantine."}


@router.post("/incidents/{incident_id}/false-positive")
def false_positive(incident_id: int, db: Session = Depends(get_db), actor: User = _soc):
    """
    Mark an incident as a false positive: resolve it and record a baseline
    feedback hint so the anomaly model can fold this context into the user's
    valid history on the next retrain.
    """
    ev = db.query(RiskEvent).filter(RiskEvent.id == incident_id).first()
    if not ev or ev.user_id not in _visible_user_ids(db, actor):
        raise HTTPException(status_code=404, detail="Incident not found")
    ev.status = "resolved"
    ev.resolution_note = f"Marked false positive by {actor.username} — added to ML baseline"
    ev.resolved_at = datetime.now(timezone.utc)
    log_event(db, "FALSE_POSITIVE", f"{actor.username} marked incident {incident_id} as false positive",
              severity="info", user_id=actor.id, extra={"incident_id": incident_id, "ml_feedback": True})
    db.commit()
    return {"message": "Marked as false positive and queued for ML baseline update."}


# ── Work hours: the analyst decides what counts as an unusual login ──────────

class ScheduleIn(BaseModel):
    timezone: str
    start_time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    end_time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")


@router.get("/schedules")
def list_schedules(db: Session = Depends(get_db), actor: User = _soc):
    ids = _visible_user_ids(db, actor)
    saved = {s.user_id: s for s in db.query(WorkSchedule).filter(WorkSchedule.user_id.in_(ids))}
    return [{
        "user_id": u.id, "username": u.username,
        "timezone": getattr(saved.get(u.id), "timezone", None),
        "start_time": getattr(saved.get(u.id), "start_time", None),
        "end_time": getattr(saved.get(u.id), "end_time", None),
    } for u in db.query(User).filter(User.id.in_(ids)).order_by(User.username)]


@router.put("/schedules/{user_id}")
def set_schedule(user_id: int, body: ScheduleIn, db: Session = Depends(get_db), actor: User = _soc):
    if user_id not in _visible_user_ids(db, actor):
        raise HTTPException(status_code=404, detail="User not found in your workspace")
    if user_id == actor.id and actor.role != UserRole.admin:
        raise HTTPException(status_code=403, detail="Ask an admin to set your own hours")
    if not zone(body.timezone):
        raise HTTPException(status_code=400, detail="Unknown timezone. Use a name like Asia/Kolkata")
    if body.start_time == body.end_time:
        raise HTTPException(status_code=400, detail="Start and end time must differ")
    row = db.query(WorkSchedule).filter(WorkSchedule.user_id == user_id).first() or WorkSchedule(user_id=user_id)
    row.timezone, row.start_time, row.end_time = body.timezone, body.start_time, body.end_time
    row.set_by = actor.id
    db.add(row)
    db.add(AuditLog(user_id=user_id, event_type="SCHEDULE_CHANGED", severity="info",
                    message=f"{actor.username} set hours {body.start_time}-{body.end_time} {body.timezone}"))
    db.commit()
    return {"message": "Saved"}
