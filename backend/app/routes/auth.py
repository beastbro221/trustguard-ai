# routes/auth.py — Authentication: login, logout, and current-user endpoints.
#
# Flow:
#   1. Validate credentials
#   2. Check multi-feature anomaly context (hour, failed attempts, IP)
#   3. Assign initial trust score with any applicable penalties
#   4. Create ActiveSession record
#   5. Issue signed JWT

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.user import ActiveSession, User, UserRole
from app.services.anomaly_model import LoginContext, score_anomaly
from app.services.audit_logger import EventType, log_event
from app.services.risk_engine import apply_penalty, build_assessment
from app.utils.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    username: str
    password: str


class RegisterRequest(BaseModel):
    username: str
    email: str
    password: str
    role: Optional[UserRole] = UserRole.user


class LoginResponse(BaseModel):
    access_token:     str
    token_type:       str
    username:         str
    role:             str
    trust_score:      float
    risk_level:       str
    anomaly_detected: bool
    session_terminated: bool
    access_policy:    str


# ── Helpers ───────────────────────────────────────────────────────────────────

def _get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    return forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "unknown")


# ── Seed users (bootstrapped on startup) ─────────────────────────────────────

def seed_users(db: Session):
    """Create default users if the DB is empty. Remove in production."""
    defaults = [
        {"username": "admin",   "email": "admin@trustguard.ai",   "password": "Admin123!",    "role": UserRole.admin},
        {"username": "analyst", "email": "analyst@trustguard.ai", "password": "Analyst123!",  "role": UserRole.analyst},
        {"username": "user",    "email": "user@trustguard.ai",    "password": "User123!",     "role": UserRole.user},
    ]
    for d in defaults:
        if not db.query(User).filter(User.username == d["username"]).first():
            db.add(User(
                username        = d["username"],
                email           = d["email"],
                hashed_password = hash_password(d["password"]),
                role            = d["role"],
            ))
    db.commit()


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    """
    Authenticate a user and issue a JWT with initial trust assessment.
    """
    client_ip = _get_client_ip(request)
    user = db.query(User).filter(User.username == payload.username).first()

    # ── Credential check ─────────────────────────────────────────────────────
    if not user or not verify_password(payload.password, user.hashed_password):
        # Record failed attempt
        if user:
            user.failed_attempts += 1
            db.commit()
        log_event(db, EventType.LOGIN_FAILED,
                  f"Failed login for '{payload.username}'",
                  severity="warning", ip_address=client_ip)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Invalid username or password")

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")

    # ── Build anomaly context ─────────────────────────────────────────────────
    current_hour = datetime.now(timezone.utc).hour
    ip_changed   = 1 if (user.last_ip and user.last_ip != client_ip) else 0
    ctx = LoginContext(
        login_hour      = current_hour,
        failed_attempts = min(user.failed_attempts, 5),
        ip_changed      = ip_changed,
        request_rate    = 10.0,  # baseline at login
    )
    is_anomalous, anomaly_score = score_anomaly(ctx)

    # ── Trust score calculation ───────────────────────────────────────────────
    score = float(settings.INITIAL_TRUST_SCORE)
    if is_anomalous:
        score = apply_penalty(score, settings.ANOMALY_PENALTY)
    if ip_changed:
        score = apply_penalty(score, settings.IP_CHANGE_PENALTY)
    if user.failed_attempts > 0:
        score = apply_penalty(score, min(user.failed_attempts * settings.FAILED_LOGIN_PENALTY, 30))

    # ── Reset failed attempts after successful login ───────────────────────────
    user.failed_attempts = 0
    user.last_ip         = client_ip
    user.last_login      = datetime.now(timezone.utc)
    db.commit()

    # ── Issue JWT ─────────────────────────────────────────────────────────────
    token = create_access_token({"sub": user.username, "role": user.role.value})
    claims = {"sub": user.username}  # minimal — jti embedded by create_access_token

    # Extract jti from the token to link session record
    from app.utils.security import decode_token
    decoded = decode_token(token)
    jti = decoded.get("jti", "")

    # ── Persist active session ────────────────────────────────────────────────
    session = ActiveSession(
        user_id      = user.id,
        token_jti    = jti,
        trust_score  = score,
        risk_level   = build_assessment(score)["risk_level"],
        ip_address   = client_ip,
        anomaly_count = 1 if is_anomalous else 0,
    )
    db.add(session)
    db.commit()

    # ── Audit log ─────────────────────────────────────────────────────────────
    log_event(db, EventType.LOGIN_SUCCESS,
              f"User '{user.username}' authenticated. Score={score:.0f}",
              user_id=user.id, ip_address=client_ip,
              extra={"anomaly": is_anomalous, "score": score})
    if is_anomalous:
        log_event(db, EventType.ANOMALY_DETECTED,
                  f"Anomaly at login for '{user.username}' (hour={current_hour}, ip_change={ip_changed})",
                  severity="warning", user_id=user.id, ip_address=client_ip,
                  extra={"anomaly_score": anomaly_score})

    assessment = build_assessment(score, is_anomalous, anomaly_score)
    return LoginResponse(
        access_token      = token,
        token_type        = "bearer",
        username          = user.username,
        role              = user.role.value,
        **{k: assessment[k] for k in ["trust_score", "risk_level", "session_terminated",
                                       "anomaly_detected", "access_policy"]},
    )


@router.post("/logout")
def logout(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Deactivate all sessions for the current user."""
    db.query(ActiveSession).filter(
        ActiveSession.user_id == current_user.id,
        ActiveSession.is_active == True
    ).update({"is_active": False})
    db.commit()
    log_event(db, EventType.LOGOUT, f"User '{current_user.username}' logged out",
              user_id=current_user.id)
    return {"message": "Logged out successfully"}


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Return the authenticated user's profile and active session state."""
    session = db.query(ActiveSession).filter(
        ActiveSession.user_id == current_user.id,
        ActiveSession.is_active == True
    ).order_by(ActiveSession.created_at.desc()).first()

    return {
        "id":          current_user.id,
        "username":    current_user.username,
        "email":       current_user.email,
        "role":        current_user.role.value,
        "trust_score": session.trust_score if session else 0,
        "risk_level":  session.risk_level if session else "Unknown",
        "last_login":  current_user.last_login.isoformat() if current_user.last_login else None,
    }


@router.post("/register")
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    """Register a new user. In production, restrict to admin-only."""
    if db.query(User).filter(
        (User.username == payload.username) | (User.email == payload.email)
    ).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="Username or email already exists")
    user = User(
        username        = payload.username,
        email           = payload.email,
        hashed_password = hash_password(payload.password),
        role            = payload.role,
    )
    db.add(user)
    db.commit()
    return {"message": f"User '{payload.username}' created with role '{payload.role.value}'"}