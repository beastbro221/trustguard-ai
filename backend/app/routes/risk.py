# routes/risk.py — Trust score management endpoints.
# Uses PyJWT (import jwt) — replaces python-jose.

from datetime import datetime, timezone

import jwt
from fastapi import APIRouter, Header, HTTPException, status
from pydantic import BaseModel

from app.config import settings
from app.services.anomaly_model import is_anomalous_login
from app.services.risk_engine import (
    apply_anomaly_penalty,
    apply_suspicious_penalty,
    build_trust_response,
)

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
    authorization: str = Header(default=None),
):
    """Periodic trust reassessment — called every 30s by the dashboard."""
    _require_auth(authorization)

    hour    = datetime.now(timezone.utc).hour
    anomaly = is_anomalous_login(hour)
    score   = apply_anomaly_penalty(body.current_score) if anomaly else body.current_score

    return build_trust_response(score, anomaly_detected=anomaly)


@router.post("/simulate-suspicious", response_model=TrustAssessment)
def simulate_suspicious(
    body: ScoreRequest,
    authorization: str = Header(default=None),
):
    """Simulate a suspicious user action — applies the suspicious penalty."""
    _require_auth(authorization)

    score   = apply_suspicious_penalty(body.current_score)
    hour    = datetime.now(timezone.utc).hour
    anomaly = is_anomalous_login(hour)
    if anomaly:
        score = apply_anomaly_penalty(score)

    return build_trust_response(score, anomaly_detected=anomaly)


@router.get("/thresholds")
def get_thresholds():
    """Return configured risk thresholds for UI rendering."""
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