# routes/auth.py — Login, register, and /me endpoints.
# Uses PyJWT (import jwt) — replaces python-jose.

from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.user import User
from app.services.anomaly_model import is_anomalous_login
from app.services.risk_engine import apply_anomaly_penalty, build_trust_response
from app.utils.security import hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["Authentication"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    username: str
    password: str


class RegisterRequest(BaseModel):
    username: str
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token:       str
    token_type:         str
    username:           str
    trust_score:        int
    risk_level:         str
    anomaly_detected:   bool
    session_terminated: bool
    access_policy:      str


# ── Helper ────────────────────────────────────────────────────────────────────

def _create_token(data: dict) -> str:
    """Sign and return a JWT string using PyJWT."""
    payload = data.copy()
    payload["exp"] = datetime.now(timezone.utc) + timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    # PyJWT.encode() always returns a str in v2+
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    """
    Authenticate and issue a JWT with initial trust assessment.
    Steps:
      1. Verify credentials against the database.
      2. Run the current UTC hour through the Isolation Forest.
      3. Calculate initial trust score (apply anomaly penalty if flagged).
      4. Return signed JWT + full trust assessment.
    """
    user = db.query(User).filter(User.username == payload.username).first()

    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is disabled",
        )

    # Anomaly detection on login hour
    current_hour = datetime.now(timezone.utc).hour
    anomaly = is_anomalous_login(current_hour)

    # Trust score
    score = settings.INITIAL_TRUST_SCORE
    if anomaly:
        score = apply_anomaly_penalty(score)

    # Update last login timestamp
    user.last_login = datetime.now(timezone.utc)
    db.commit()

    token      = _create_token({"sub": user.username, "trust_score": score})
    assessment = build_trust_response(score, anomaly_detected=anomaly)

    return TokenResponse(
        access_token = token,
        token_type   = "bearer",
        username     = user.username,
        **assessment,
    )


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    """Register a new user."""
    if db.query(User).filter(
        (User.username == payload.username) | (User.email == payload.email)
    ).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username or email already taken",
        )
    db.add(User(
        username        = payload.username,
        email           = payload.email,
        hashed_password = hash_password(payload.password),
    ))
    db.commit()
    return {"message": f"User '{payload.username}' created"}


@router.get("/me")
def get_me(token: str, db: Session = Depends(get_db)):
    """Decode a token and return the user's profile."""
    try:
        claims   = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM]
        )
        username = claims.get("sub")
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )

    user = db.query(User).filter(User.username == username).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    return {
        "id":         user.id,
        "username":   user.username,
        "email":      user.email,
        "is_active":  user.is_active,
        "last_login": user.last_login.isoformat() if user.last_login else None,
    }