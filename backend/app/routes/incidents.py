# routes/incidents.py — Incident Response Center: alert triage workflow.
#
#   GET  /api/v1/incidents              — list incidents (workspace-scoped, filterable)
#   POST /api/v1/incidents/{id}/assign  — assign to self (or a user)
#   POST /api/v1/incidents/{id}/resolve — resolve with a note
#   POST /api/v1/incidents/{id}/escalate
#   POST /api/v1/incidents/{id}/suppress

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import Optional

from app.database import get_db
from app.models.user import User, AuditLog
from app.models.risk_event import RiskEvent
from app.services.audit_logger import log_event
from app.utils.security import get_current_user
from app.routes.mvp import _visible_user_ids

router = APIRouter(prefix="/incidents", tags=["Incident Response"])


class ResolveRequest(BaseModel):
    note: Optional[str] = None


class AssignRequest(BaseModel):
    assignee_id: Optional[int] = None   # defaults to the caller


def _get_incident(db: Session, user: User, incident_id: int) -> RiskEvent:
    visible = _visible_user_ids(db, user)
    ev = db.query(RiskEvent).filter(RiskEvent.id == incident_id).first()
    if not ev or ev.user_id not in visible:
        raise HTTPException(status_code=404, detail="Incident not found")
    return ev


def _serialize(db: Session, ev: RiskEvent) -> dict:
    subject = db.query(User).filter(User.id == ev.user_id).first()
    assignee = db.query(User).filter(User.id == ev.assignee_id).first() if ev.assignee_id else None
    return {
        "id": ev.id,
        "risk_type": ev.risk_type,
        "severity": ev.severity,
        "message": ev.message,
        "trust_score": ev.trust_score,
        "status": ev.status,
        "subject": subject.username if subject else None,
        "assignee": assignee.username if assignee else None,
        "resolution_note": ev.resolution_note,
        "timestamp": ev.timestamp.isoformat() if ev.timestamp else None,
        "resolved_at": ev.resolved_at.isoformat() if ev.resolved_at else None,
    }


@router.get("")
def list_incidents(
    status: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """List incidents in the caller's workspace, newest first."""
    visible = _visible_user_ids(db, user)
    q = db.query(RiskEvent).filter(RiskEvent.user_id.in_(visible))
    if status:
        q = q.filter(RiskEvent.status == status)
    if severity:
        q = q.filter(RiskEvent.severity == severity)
    events = q.order_by(RiskEvent.timestamp.desc()).limit(200).all()
    return [_serialize(db, e) for e in events]


@router.get("/summary")
def incident_summary(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Counts by status and severity for the workspace."""
    visible = _visible_user_ids(db, user)
    rows = db.query(RiskEvent).filter(RiskEvent.user_id.in_(visible)).all()
    by_status, by_sev = {}, {}
    for e in rows:
        by_status[e.status] = by_status.get(e.status, 0) + 1
        by_sev[e.severity] = by_sev.get(e.severity, 0) + 1
    return {"total": len(rows), "by_status": by_status, "by_severity": by_sev,
            "open": by_status.get("open", 0) + by_status.get("assigned", 0) + by_status.get("escalated", 0)}


@router.post("/{incident_id}/assign")
def assign(incident_id: int, body: AssignRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    ev = _get_incident(db, user, incident_id)
    ev.assignee_id = body.assignee_id or user.id
    ev.status = "assigned"
    db.commit()
    log_event(db, "INCIDENT_ASSIGNED", f"Incident {incident_id} assigned by {user.username}",
              severity="info", user_id=user.id, extra={"incident_id": incident_id})
    return _serialize(db, ev)


@router.post("/{incident_id}/resolve")
def resolve(incident_id: int, body: ResolveRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    ev = _get_incident(db, user, incident_id)
    ev.status = "resolved"
    ev.resolution_note = body.note
    ev.resolved_at = datetime.now(timezone.utc)
    db.commit()
    log_event(db, "INCIDENT_RESOLVED", f"Incident {incident_id} resolved by {user.username}",
              severity="info", user_id=user.id, extra={"incident_id": incident_id})
    return _serialize(db, ev)


@router.post("/{incident_id}/escalate")
def escalate(incident_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    ev = _get_incident(db, user, incident_id)
    ev.status = "escalated"
    ev.severity = "critical"
    db.commit()
    log_event(db, "INCIDENT_ESCALATED", f"Incident {incident_id} escalated by {user.username}",
              severity="critical", user_id=user.id, extra={"incident_id": incident_id})
    return _serialize(db, ev)


@router.post("/{incident_id}/suppress")
def suppress(incident_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    ev = _get_incident(db, user, incident_id)
    ev.status = "suppressed"
    db.commit()
    log_event(db, "INCIDENT_SUPPRESSED", f"Incident {incident_id} suppressed by {user.username}",
              severity="warning", user_id=user.id, extra={"incident_id": incident_id})
    return _serialize(db, ev)
