import uuid
import jwt  # Changed from 'from jose import jwt'
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Request, Depends, Header, HTTPException, status
# PyJWT uses specific exception classes
from jwt.exceptions import InvalidTokenError 
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.user import User, UserRole
from app.models.revoked_token import RevokedToken


# ── Password hashing ──────────────────────────────────────────────────────────

# ── Password hashing ──────────────────────────────────────────────────────────
_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(plain: str) -> str:
    return _pwd_context.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    return _pwd_context.verify(plain, hashed)

# ── JWT ───────────────────────────────────────────────────────────────────────

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    payload = data.copy()
    now = datetime.now(timezone.utc)
    expire = now + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    payload.update({"exp": expire, "iat": now, "jti": str(uuid.uuid4()), "purpose": "access"})
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_mfa_pending_token(username: str) -> str:
    """Short-lived token (5 min) that only authorises /auth/mfa-verify."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": username,
        "purpose": "mfa_pending",
        "exp": now + timedelta(minutes=5),
        "iat": now,
        "jti": str(uuid.uuid4()),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_token(token: str) -> dict:
    """Decode and validate a JWT. Raises 401 on any failure."""
    try:
        # PyJWT requires 'algorithms' as a list
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except InvalidTokenError:  # Changed from JWTError
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token is invalid or has expired",
            headers={"WWW-Authenticate": "Bearer"},
        )

# ── FastAPI dependencies ──────────────────────────────────────────────────────

def _extract_token(authorization: str = Header(default=None)) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Authorization header",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return authorization.split(" ", 1)[1]


def get_current_user(
    token: str = Depends(_extract_token),
    db: Session = Depends(get_db),
    request: Request = None,
) -> User:
    claims = decode_token(token)
    username: str = claims.get("sub")
    if not username:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token payload")

    user = db.query(User).filter(User.username == username).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")

    # Email links (reset, verify) carry a "type". They must never work as a login.
    if claims.get("type"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")

    # Tokens issued to connected apps are not logins to TrustGuard itself.
    if claims.get("client_id") or claims.get("iss"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")

    # Reject MFA-pending tokens — they may only be used at /auth/mfa-verify.
    if claims.get("purpose") == "mfa_pending":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="MFA verification required. Use POST /api/v1/auth/mfa-verify.",
        )

    # ── Token revocation check (offboarding / logout-all) ─────────────────────
    # Reject tokens issued before the user's revocation cutoff.
    # JWT 'iat' is whole-seconds, so compare at second precision to avoid
    # falsely revoking a token issued in the same second as the cutoff.
    cutoff = getattr(user, "tokens_valid_after", None)
    iat = claims.get("iat")
    if cutoff and iat is not None:
        try:
            cutoff_aware = cutoff if cutoff.tzinfo else cutoff.replace(tzinfo=timezone.utc)
            if int(iat) < int(cutoff_aware.timestamp()):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Token has been revoked. Please log in again.",
                )
        except (TypeError, ValueError):
            pass

    jti = claims.get("jti")
    if jti and db.query(RevokedToken).filter(RevokedToken.jti == jti).first():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="You are signed out. Please log in again.")

    from app.services.policy import check_maintenance
    check_maintenance(db, user)

    # Analysts investigate; they do not manage the company, its billing or integrations.
    managed = ("/api/v1/orgs", "/api/v1/billing", "/api/v1/webhooks", "/api/v1/whitelabel", "/api/v1/apps")
    if (request is not None and user.role == UserRole.analyst and not user.is_superadmin
            and request.method not in ("GET", "HEAD", "OPTIONS")
            and request.url.path.startswith(managed)):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only a company admin can do this.")

    return user


def require_superadmin(current_user: "User" = Depends(get_current_user)) -> "User":
    """Dependency that allows only platform superadmins (Phase 3)."""
    if not getattr(current_user, "is_superadmin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Superadmin access required",
        )
    return current_user


def require_role(*roles: UserRole):
    def _check(current_user: User = Depends(get_current_user)):
        if current_user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires role: {[r.value for r in roles]}",
            )
        return current_user
    return _check