# routes/risk.py — Trust score management endpoints.
# Uses PyJWT (import jwt) — replaces python-jose.

from datetime import datetime, timezone

import jwt
from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.user import ActiveSession, User
from app.services.anomaly_model import is_anomalous_login
from app.services.risk_engine import (
    apply_anomaly_penalty,
    apply_suspicious_penalty,
    build_trust_response,
)
from app.utils.security import get_current_user

router = APIRouter(prefix="/risk", tags=["Risk Engine"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class ScoreRequest(BaseModel):
    current_score: int


class TrustAssessment(BaseModel):
    trust_score:        int
    risk_level:         str
    session_terminated: bool
    anomaly_detected:   bool
    access_policy:      str


# ── Auth helper ───────────────────────────────────────────────────────────────

def _require_auth(authorization: str) -> dict:
    """Validate the Bearer token using PyJWT. Returns decoded claims."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Authorization header",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = authorization.split(" ", 1)[1]
    try:
        return jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM]
        )
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token is invalid or expired",
            headers={"WWW-Authenticate": "Bearer"},
        )


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/assess", response_model=TrustAssessment)
def assess_trust(
    body: ScoreRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Periodic trust reassessment — called every 30s by the dashboard.

    H5 fix: the trust score is read from the most recent active DB session for
    this user; the client-supplied value is ignored.  This prevents a client
    from sending current_score=100 to bypass degraded trust.
    """
    latest_session = (
        db.query(ActiveSession)
        .filter(
            ActiveSession.user_id == current_user.id,
            ActiveSession.is_active == True,
        )
        .order_by(ActiveSession.created_at.desc())
        .first()
    )

    if latest_session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active session found for this user",
        )

    score = int(latest_session.trust_score)
    hour  = datetime.now(timezone.utc).hour
    anomaly = is_anomalous_login(hour)
    if anomaly:
        score = apply_anomaly_penalty(score)
        latest_session.trust_score = float(score)
        db.commit()

    return build_trust_response(score, anomaly_detected=anomaly)


@router.post("/simulate-suspicious", response_model=TrustAssessment)
def simulate_suspicious(
    body: ScoreRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Simulate a suspicious user action — applies the suspicious penalty against the server-side score."""
    latest_session = (
        db.query(ActiveSession)
        .filter(ActiveSession.user_id == current_user.id, ActiveSession.is_active == True)
        .order_by(ActiveSession.created_at.desc())
        .first()
    )
    score = int(latest_session.trust_score) if latest_session else 100
    score = apply_suspicious_penalty(score)
    hour  = datetime.now(timezone.utc).hour
    anomaly = is_anomalous_login(hour)
    if anomaly:
        score = apply_anomaly_penalty(score)
    if latest_session:
        latest_session.trust_score = float(score)
        db.commit()
    return build_trust_response(score, anomaly_detected=anomaly)


@router.get("/thresholds")
def get_thresholds(_: User = Depends(get_current_user)):
    """Return configured risk thresholds for UI rendering (authenticated)."""
    return {
        "initial_score":          settings.INITIAL_TRUST_SCORE,
        "session_kill_threshold": settings.SESSION_KILL_THRESHOLD,
        "anomaly_penalty":        settings.ANOMALY_PENALTY,
        "suspicious_penalty":     settings.SUSPICIOUS_PENALTY,
        "risk_bands": {
            "Low":      [75, 100],
            "Medium":   [50, 74],
            "High":     [30, 49],
            "Critical": [0,  29],
        },
    }