# routes/risk.py — Trust score management: periodic assessment, simulation, history.

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.user import ActiveSession, User
from app.services.anomaly_model import LoginContext, score_anomaly
from app.services.audit_logger import EventType, log_event
from app.services.risk_engine import apply_penalty, build_assessment
from app.utils.security import get_current_user

router = APIRouter(prefix="/risk", tags=["Risk Engine"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class AssessRequest(BaseModel):
    current_score: float
    request_rate:  float = 10.0   # simulated requests/min from frontend


class TrustAssessment(BaseModel):
    trust_score:       float
    risk_level:        str
    session_terminated: bool
    anomaly_detected:  bool
    anomaly_score:     float
    access_policy:     str


# ── Helpers ───────────────────────────────────────────────────────────────────

def _get_client_ip(request: Request) -> str:
    fwd = request.headers.get("X-Forwarded-For")
    return fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "unknown")


def _get_active_session(user: User, db: Session) -> ActiveSession | None:
    return db.query(ActiveSession).filter(
        ActiveSession.user_id == user.id,
        ActiveSession.is_active == True
    ).order_by(ActiveSession.created_at.desc()).first()


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/assess", response_model=TrustAssessment)
def assess_trust(
    body: AssessRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Periodic trust reassessment (called every 5 s by the frontend).
    Re-runs the anomaly model and updates the session record.
    """
    client_ip    = _get_client_ip(request)
    current_hour = datetime.now(timezone.utc).hour

    # Detect IP change since session creation
    session    = _get_active_session(current_user, db)
    ip_changed = 1 if (session and session.ip_address != client_ip) else 0

    ctx = LoginContext(
        login_hour      = current_hour,
        failed_attempts = current_user.failed_attempts,
        ip_changed      = ip_changed,
        request_rate    = body.request_rate,
    )
    is_anomalous, anomaly_score = score_anomaly(ctx)

    score = body.current_score
    if is_anomalous:
        score = apply_penalty(score, settings.ANOMALY_PENALTY)
    if ip_changed:
        score = apply_penalty(score, settings.IP_CHANGE_PENALTY)
        log_event(db, EventType.IP_CHANGED,
                  f"IP change detected for '{current_user.username}'",
                  severity="warning", user_id=current_user.id,
                  extra={"old_ip": session.ip_address if session else None, "new_ip": client_ip})

    # Update session record
    if session:
        session.trust_score  = score
        session.risk_level   = build_assessment(score)["risk_level"]
        session.ip_address   = client_ip
        if is_anomalous:
            session.anomaly_count += 1
        if score < settings.SESSION_KILL_THRESHOLD:
            session.is_active = False
            log_event(db, EventType.SESSION_TERMINATED,
                      f"Session auto-terminated for '{current_user.username}' — score={score:.0f}",
                      severity="critical", user_id=current_user.id)
        db.commit()

    if is_anomalous:
        log_event(db, EventType.ANOMALY_DETECTED,
                  f"Anomaly detected during session for '{current_user.username}'",
                  severity="warning", user_id=current_user.id,
                  extra={"score": score, "anomaly_score": anomaly_score})

    return build_assessment(score, is_anomalous, anomaly_score)


@router.post("/simulate-suspicious", response_model=TrustAssessment)
def simulate_suspicious(
    body: AssessRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Simulate a suspicious action (geo-velocity, mass download, privilege escalation, etc.)
    Applies the suspicious penalty and re-runs full assessment.
    """
    score      = apply_penalty(body.current_score, settings.SUSPICIOUS_PENALTY)
    client_ip  = _get_client_ip(request)
    current_hour = datetime.now(timezone.utc).hour

    ctx = LoginContext(
        login_hour      = current_hour,
        failed_attempts = current_user.failed_attempts,
        ip_changed      = 0,
        request_rate    = body.request_rate,
    )
    is_anomalous, anomaly_score = score_anomaly(ctx)
    if is_anomalous:
        score = apply_penalty(score, settings.ANOMALY_PENALTY)

    # Update session
    session = _get_active_session(current_user, db)
    if session:
        session.trust_score = score
        session.risk_level  = build_assessment(score)["risk_level"]
        if score < settings.SESSION_KILL_THRESHOLD:
            session.is_active = False
        db.commit()

    log_event(db, EventType.SUSPICIOUS_ACTIVITY,
              f"Suspicious activity simulated for '{current_user.username}' — score={score:.0f}",
              severity="warning", user_id=current_user.id, ip_address=client_ip,
              extra={"score": score, "penalty": settings.SUSPICIOUS_PENALTY})

    return build_assessment(score, is_anomalous, anomaly_score)


@router.get("/thresholds")
def get_thresholds():
    """Expose risk band configuration for UI rendering."""
    return {
        "initial_score":         settings.INITIAL_TRUST_SCORE,
        "session_kill_threshold": settings.SESSION_KILL_THRESHOLD,
        "penalties": {
            "anomaly":     settings.ANOMALY_PENALTY,
            "suspicious":  settings.SUSPICIOUS_PENALTY,
            "failed_login": settings.FAILED_LOGIN_PENALTY,
            "ip_change":   settings.IP_CHANGE_PENALTY,
        },
        "risk_bands": {
            "Low":      [75, 100],
            "Medium":   [50, 74],
            "High":     [30, 49],
            "Critical": [0,  29],
        },
    }