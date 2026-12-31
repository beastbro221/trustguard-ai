# routes/auth.py — Login, register, email verification, and /me endpoints.
# Uses PyJWT (import jwt) — replaces python-jose.

import hashlib
import hmac
import logging
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, Depends, Header, HTTPException, status, Query, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import Optional

from app.config import settings
from app.database import get_db
from app.models.user import User, UserRole, ActiveSession, AuditLog
from app.models.organization import Organization, OrgMembership
from app.models.risk_event import RiskEvent
from app.models.work_schedule import WorkSchedule
from app.services.work_schedule import is_unusual_login
from app.services.login_events import notify_login
from app.services.access_rules import apply_access_rules
from app.services.geofence import allowed_here, raise_request
from app.routes.geofence import Location
from app.services.policy import apply_workspace_policy, check_maintenance, check_signups_open
from app.services.anomaly_model import is_anomalous_login, score_anomaly, LoginContext
from app.services.risk_engine import apply_anomaly_penalty, build_trust_response
from app.services import mvp_trust
from app.services import behavioral
from app.services import threat_intel
from app.models.mfa import MFAEnrollment, MFABackupCode, WebAuthnCredential
from app.models.revoked_token import RevokedToken
from app.models.tenant_settings import TenantSettings
from app.services.mfa import verify_code, verify_backup_code
from app.services.email_service import (
    _send_email,
    send_verification_email,
    send_password_reset_email,
    decode_email_token,
)
from app.utils.passwords import check_password
from app.utils.security import hash_password, verify_password, get_current_user, create_mfa_pending_token

router = APIRouter(prefix="/auth", tags=["Authentication"])
logger = logging.getLogger("trustguard.auth")


# ── Schemas ───────────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    username: str
    password: str
    timezone: Optional[str] = None   # the device's region, e.g. Asia/Kolkata
    location: Optional[Location] = None   # only asked for when a boundary applies


class RegisterRequest(BaseModel):
    username: str
    email: str
    password: str


class SignupRequest(BaseModel):
    """Atomic B2B onboarding — creates user + organization + billing customer."""
    username: str
    email: str
    password: str
    org_name: str
    domain: Optional[str] = None
    plan: Optional[str] = "free"   # free | pro | enterprise
    accept_tos: bool = False


class ForgotPasswordRequest(BaseModel):
    email: str


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


class TokenResponse(BaseModel):
    access_token:       str
    token_type:         str
    username:           str
    trust_score:        int
    risk_level:         str
    anomaly_detected:   bool
    session_terminated: bool
    access_policy:      str
    mfa_methods:        list = []     # "passkey", "totp" or "email"
    mfa_pending:        bool = False   # True when a TOTP/OTP step is required


# ── Helper ────────────────────────────────────────────────────────────────────

def _create_token(data: dict) -> str:
    """Sign and return a JWT string using PyJWT."""
    payload = data.copy()
    now = datetime.now(timezone.utc)
    payload["jti"] = str(uuid.uuid4())
    payload["iat"] = now
    payload["exp"] = now + timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    # PyJWT.encode() always returns a str in v2+
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    return _sign_in(payload, request, db)


def _sign_in(payload: LoginRequest, request: Request, db: Session, passkey_user: Optional[User] = None,
             verified_user: Optional[User] = None):
    """
    Authenticate and run the MVP Zero-Trust assessment.

    Steps:
      1. Verify credentials.
      2. Collect behavioral signals (login hour, device, IP-derived country).
      3. Detect new device / new country / unusual time / anomaly.
      4. Compute the MVP trust score and adaptive decision.
      5. Persist the session, raise alerts, and write audit logs.
      6. Return a signed JWT + full trust assessment.

    Login accepts the username field (the frontend may pass the email here).
    """
    # passkey_user is set only after a passkey has been cryptographically verified.
    # verified_user was proven by single sign-on; unlike a passkey it may still need MFA.
    proven = passkey_user or verified_user
    user = proven or (
        db.query(User)
        .filter((User.username == payload.username) | (User.email == payload.username))
        .first()
    )

    ip = behavioral.client_ip(request)
    user_agent = request.headers.get("user-agent")

    # Task 6: per-account rate limit — 5 failures in 15 minutes → 429.
    if user and not proven:
        _window = datetime.now(timezone.utc) - timedelta(minutes=15)
        _recent_failures = (
            db.query(AuditLog)
            .filter(
                AuditLog.user_id == user.id,
                AuditLog.event_type == "LOGIN_FAILED",
                AuditLog.created_at >= _window,
            )
            .count()
        )
        if _recent_failures >= 5:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many failed login attempts. Try again in 15 minutes.",
                headers={"Retry-After": "900"},
            )

    if not proven and (not user or not verify_password(payload.password, user.hashed_password)):
        # ── Phase 3: failed-login threat detection ───────────────────────────
        from app.services import threat_detection
        threat_detection.record_failed_login(ip, payload.username)
        analysis = threat_detection.analyze_failed_logins(ip, payload.username)
        if user and analysis["findings"]:
            for f in analysis["findings"]:
                db.add(RiskEvent(user_id=user.id, risk_type=f["type"], severity=f["severity"],
                                 message=f["detail"]))
        if analysis["findings"]:
            db.add(AuditLog(user_id=user.id if user else None, event_type="LOGIN_FAILED",
                            severity="critical",
                            message="; ".join(f["detail"] for f in analysis["findings"]),
                            ip_address=ip))
        else:
            db.add(AuditLog(user_id=user.id if user else None, event_type="LOGIN_FAILED",
                            severity="warning", message="Invalid credentials", ip_address=ip))
        if user:
            user.failed_attempts = (user.failed_attempts or 0) + 1
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is disabled",
        )

    if not user.email_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email not verified. Please check your inbox for the verification link.",
        )

    check_maintenance(db, user)

    # Geo-fence: people with a work boundary must be inside it or approved.
    if not allowed_here(db, user.id, payload.location):
        if payload.location is None:
            raise HTTPException(status_code=428, detail="Allow location access to sign in.")
        raise_request(db, user.id, payload.location)
        db.commit()
        raise HTTPException(status_code=403, detail="You are outside your work boundary. "
                            "Ask your analyst for permission, then sign in again.")

    # ── 2. Behavioral signals ────────────────────────────────────────────────
    now = datetime.now(timezone.utc)
    hour = now.hour
    ip = behavioral.client_ip(request)
    user_agent = request.headers.get("user-agent")
    device = behavioral.parse_device(user_agent)
    country = behavioral.derive_country(ip, request.headers.get("cf-ipcountry"))

    # ── 3. Risk factors (query history BEFORE creating the new session) ───────
    anomaly_flag, anomaly_score = score_anomaly(LoginContext(
        login_hour=hour,
        failed_attempts=user.failed_attempts or 0,
        ip_changed=0,
        request_rate=15.0,
    ))
    factors = mvp_trust.TrustFactors(
        new_device   = behavioral.is_new_device(db, user.id, device),
        new_country  = behavioral.is_new_country(db, user.id, country),
        anomaly      = bool(anomaly_flag),
        unusual_time = is_unusual_login(
            db.query(WorkSchedule).filter(WorkSchedule.user_id == user.id).first(),
            now, payload.timezone),
    )

    # ── 4. Trust score + decision ────────────────────────────────────────────
    assessment = mvp_trust.compute_trust(factors)
    score = assessment["trust_score"]

    # ── 4b. Threat intelligence (IP reputation: known-bad / Tor / proxy) ──────
    threat = threat_intel.classify_ip(ip or "")
    threat_hit = bool(threat.get("is_known_threat"))
    if threat_hit:
        score = max(0, score - 35)
        assessment["trust_score"] = score
        assessment["risk_level"] = mvp_trust.risk_level(score)
        assessment["decision"] = mvp_trust.decide(score)
        assessment["session_terminated"] = assessment["decision"] == "terminate"
        assessment["breakdown"].append(
            {"factor": f"Threat Intel ({threat.get('threat_type') or 'malicious IP'})", "penalty": -35})

    # ── 4c. SOC quarantine override ───────────────────────────────────────────
    if getattr(user, "is_quarantined", False):
        score = min(score, 15)
        assessment["trust_score"] = score
        assessment["risk_level"] = mvp_trust.risk_level(score)
        assessment["decision"] = "terminate"
        assessment["forced"] = True
        assessment["session_terminated"] = True
        assessment["breakdown"].append({"factor": "Quarantined by SOC", "penalty": -100})

    # ── 4d. Phase 3: impossible travel + session hijack ───────────────────────
    from app.services import threat_detection as _td
    from app.services import device_fingerprint as _df
    travel = _td.detect_impossible_travel(db, user.id, country)
    hijack = _td.detect_session_hijack(db, user.id, device)
    _extra_events = []
    if travel.get("impossible"):
        score = max(0, score - 30)
        assessment["breakdown"].append(
            {"factor": f"Impossible Travel ({travel['from']}→{travel['to']})", "penalty": -30})
        _extra_events.append(("impossible_travel", "critical",
                              f"Impossible travel: {travel['from']} → {travel['to']} in {travel['elapsed_hours']}h"))
    if hijack.get("hijack"):
        score = max(0, score - 25)
        assessment["breakdown"].append({"factor": "Possible Session Hijack", "penalty": -25})
        _extra_events.append(("session_hijack", "critical",
                              f"Concurrent session on {hijack['other_device']} {hijack['minutes_ago']}m ago"))
    if travel.get("impossible") or hijack.get("hijack"):
        assessment["trust_score"] = score
        assessment["risk_level"] = mvp_trust.risk_level(score)
        assessment["decision"] = mvp_trust.decide(score)
        assessment["session_terminated"] = assessment["decision"] == "terminate"

    # ── 4e. Phase 1: device registry upsert (real fingerprint) ────────────────
    try:
        parsed = _df.parse_device(_df.DeviceAttributes(user_agent=user_agent or ""))
        from app.models.device import DeviceProfile
        dp = db.query(DeviceProfile).filter(
            DeviceProfile.user_id == user.id, DeviceProfile.device_hash == parsed.device_hash).first()
        if dp:
            dp.login_count = (dp.login_count or 0) + 1
            dp.last_seen = now
            if dp.trust_level == "new" and dp.login_count >= 3:
                dp.trust_level = "trusted"
        else:
            db.add(DeviceProfile(
                user_id=user.id, device_hash=parsed.device_hash,
                os_name=parsed.os_name, os_version=parsed.os_version,
                browser_name=parsed.browser_name, browser_ver=parsed.browser_version,
                device_type=parsed.device_type, trust_level="new"))
        db.flush()
    except Exception:
        # Never let device-registry issues poison the auth transaction.
        db.rollback()

    apply_workspace_policy(db, user.id, country, score, assessment)
    rule_mfa = apply_access_rules(db, user, factors, country, assessment)

    # Workspace policy: "require MFA" upgrades an otherwise allowed login.
    if assessment["decision"] == "allow" and _workspace_requires_mfa(db, user.id):
        assessment["decision"] = "mfa"

    # ── 5. Persist session + alerts + audit ──────────────────────────────────
    # Task 10: when MFA is required, issue a short-lived pending token (no access).
    # The session is created but marked inactive until mfa-verify completes.
    # A verified passkey (device + fingerprint or PIN) already is the second factor.
    if passkey_user and assessment["decision"] == "mfa":
        score = max(score, 76)
        assessment.update(decision="allow", trust_score=score, risk_level="Low")

    # The second step follows what the person has set up.
    methods = []
    if not passkey_user and assessment["decision"] != "terminate":
        if db.query(WebAuthnCredential).filter(WebAuthnCredential.user_id == user.id).first():
            methods.append("passkey")
        if _verified_enrollment(db, user.id):
            methods.append("totp")
        if methods:
            assessment["decision"] = "mfa"                 # set up means always asked
        elif assessment["decision"] == "mfa":
            if settings.STEP_UP_WITHOUT_MFA or rule_mfa or _workspace_requires_mfa(db, user.id):
                methods.append("email")
            else:
                assessment["decision"] = "allow"           # nothing set up: do not ask

    mfa_required = assessment["decision"] == "mfa"
    if mfa_required:
        token = create_mfa_pending_token(user.username)
        pending_jti = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])["jti"]
        if methods == ["email"]:
            _send_login_code(user.email, _email_code(pending_jti))
    else:
        token = _create_token({"sub": user.username, "trust_score": score})
        pending_jti = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])["jti"]

    import json as _json
    session = ActiveSession(
        user_id       = user.id,
        token_jti     = pending_jti,
        trust_score   = float(score),
        risk_level    = assessment["risk_level"],
        ip_address    = ip,
        device        = device,
        country       = country,
        anomaly_score = round(float(anomaly_score), 4),
        factors_json  = _json.dumps({"breakdown": assessment["breakdown"], "factors": assessment["factors"]}),
        anomaly_count = 1 if factors.anomaly else 0,
        # Task 10: session is inactive until MFA is confirmed.
        is_active     = not assessment["session_terminated"] and not mfa_required,
    )
    db.add(session)

    user.last_login = now
    user.failed_attempts = 0
    user.last_ip = ip

    # Alerts / risk events
    if factors.anomaly:
        db.add(RiskEvent(user_id=user.id, risk_type="suspicious_login",
                         severity="high", trust_score=score,
                         message=f"Anomalous login at {hour:02d}:00 UTC from {country}"))
    if factors.new_device:
        db.add(RiskEvent(user_id=user.id, risk_type="new_device",
                         severity="medium", trust_score=score,
                         message=f"First login from device: {device}"))
    if factors.new_country:
        db.add(RiskEvent(user_id=user.id, risk_type="new_country",
                         severity="medium", trust_score=score,
                         message=f"First login from country: {country}"))
    if factors.unusual_time:
        db.add(RiskEvent(user_id=user.id, risk_type="unusual_time", severity="medium", trust_score=score,
                         message="Login outside the allowed work hours or region time"))
    if threat_hit:
        db.add(RiskEvent(user_id=user.id, risk_type="threat_intel",
                         severity="critical", trust_score=score,
                         message=f"Login from flagged IP {ip} ({threat.get('threat_type')}, source={threat.get('source')})"))
    for _etype, _esev, _emsg in _extra_events:
        db.add(RiskEvent(user_id=user.id, risk_type=_etype, severity=_esev,
                         trust_score=score, message=_emsg))

    # Clean login → reset this IP's failed-login tracking
    try:
        from app.services import threat_detection as _tdc
        _tdc.clear_ip(ip)
    except Exception:
        pass

    # Audit trail
    db.add(AuditLog(user_id=user.id, event_type="LOGIN", severity="info",
                    message=f"Login — trust {score} ({assessment['risk_level']})",
                    ip_address=ip))
    if assessment["decision"] == "mfa":
        db.add(AuditLog(user_id=user.id, event_type="MFA_TRIGGERED", severity="warning",
                        message=f"Step-up MFA required — trust {score}", ip_address=ip))
    elif assessment["decision"] == "terminate":
        db.add(AuditLog(user_id=user.id, event_type="SESSION_BLOCKED", severity="critical",
                        message=f"Session blocked — trust {score}", ip_address=ip))

    db.commit()

    # C3: refuse to issue a token when the trust engine decided to terminate the session.
    notify_login(db, user, score, assessment["decision"], factors.anomaly)

    if assessment["decision"] == "terminate":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access denied — trust score too low ({score}, {assessment['risk_level']} risk)",
        )

    _policies = {
        "allow":     "Full access granted",
        "mfa":       "Step-up MFA required",
    }

    return TokenResponse(
        access_token       = token,
        token_type         = "bearer",
        username           = user.username,
        trust_score        = score,
        risk_level         = assessment["risk_level"],
        anomaly_detected   = assessment["anomaly_detected"],
        session_terminated = False,
        access_policy      = _policies[assessment["decision"]],
        mfa_pending        = mfa_required,
        mfa_methods        = methods if mfa_required else [],
    )


# ── Login MFA step ────────────────────────────────────────────────────────────

class MfaVerifyRequest(BaseModel):
    code: str


def _email_code(jti: str) -> str:
    """6-digit code tied to one pending token, so nothing extra is stored."""
    digest = hmac.new(settings.SECRET_KEY.encode(), f"mfa:{jti}".encode(), hashlib.sha256).digest()
    return f"{int.from_bytes(digest[:4], 'big') % 1_000_000:06d}"


def _verified_enrollment(db: Session, user_id: int):
    return db.query(MFAEnrollment).filter(
        MFAEnrollment.user_id == user_id, MFAEnrollment.is_verified == True,
    ).first()


def _workspace_requires_mfa(db: Session, user_id: int) -> bool:
    """True if any workspace the user belongs to has "require MFA" switched on."""
    return db.query(TenantSettings).join(
        OrgMembership, OrgMembership.org_id == TenantSettings.org_id,
    ).filter(OrgMembership.user_id == user_id, TenantSettings.require_mfa == True).first() is not None


def _use_backup_code(db: Session, user_id: int, code: str) -> bool:
    """Accept an unused recovery code and mark it used."""
    for record in db.query(MFABackupCode).filter(
        MFABackupCode.user_id == user_id, MFABackupCode.is_used == False,
    ).all():
        if verify_backup_code(record.code_hash, code):
            record.is_used = True
            record.used_at = datetime.now(timezone.utc)
            return True
    return False


def _send_login_code(to: str, code: str) -> None:
    if not settings.RESEND_API_KEY and settings.DEBUG:
        logger.warning("[DEV ONLY] login code for %s: %s", to, code)
        return
    if not settings.RESEND_API_KEY or not _send_email(
            to, "Your TrustGuard login code", f"<p>Your code is <b>{code}</b>. It expires in 5 minutes.</p>"):
        raise HTTPException(status_code=503, detail="Could not send your login code. Contact your administrator.")


@router.post("/mfa-verify", response_model=TokenResponse)
def mfa_verify(body: MfaVerifyRequest, request: Request, db: Session = Depends(get_db)):
    """Exchange a pending token plus a correct code for a real access token."""
    return complete_mfa(db, request.headers.get("authorization", "")[7:], body.code)


def complete_mfa(db: Session, pending_token: str, submitted: str) -> TokenResponse:
    expired = HTTPException(status_code=401, detail="Verification expired. Please sign in again.")
    try:
        claims = jwt.decode(pending_token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except jwt.PyJWTError:
        raise expired
    if claims.get("purpose") != "mfa_pending":
        raise expired

    user = db.query(User).filter(User.username == claims.get("sub")).first()
    if not user or not user.is_active or getattr(user, "is_quarantined", False):
        raise expired
    cutoff = user.tokens_valid_after
    if cutoff and claims["iat"] < int(cutoff.replace(tzinfo=cutoff.tzinfo or timezone.utc).timestamp()):
        raise expired

    # The pending session is consumed on success, so a token works only once.
    session = db.query(ActiveSession).filter(
        ActiveSession.user_id == user.id, ActiveSession.token_jti == claims.get("jti"),
        ActiveSession.is_active == False,
    ).first()
    if not session:
        raise expired

    failures = db.query(AuditLog).filter(
        AuditLog.user_id == user.id, AuditLog.event_type == "MFA_FAILED",
        AuditLog.created_at >= datetime.now(timezone.utc) - timedelta(minutes=15),
    ).count()
    if failures >= 5:
        raise HTTPException(status_code=429, detail="Too many wrong codes. Try again in 15 minutes.")

    code = submitted.strip()
    enrollment = _verified_enrollment(db, user.id)
    if enrollment:
        ok = verify_code(enrollment.totp_secret, code)
    elif db.query(WebAuthnCredential).filter(WebAuthnCredential.user_id == user.id).first():
        ok = False                       # passkey accounts: no emailed code, only backup codes
    else:
        ok = hmac.compare_digest(code.encode(), _email_code(claims["jti"]).encode())
    ok = ok or _use_backup_code(db, user.id, code)
    if not ok:
        db.add(AuditLog(user_id=user.id, event_type="MFA_FAILED", severity="warning",
                        message="Wrong login verification code"))
        db.commit()
        raise HTTPException(status_code=401, detail="Wrong code")

    score = 76                      # verified: counts as a trusted session from now on
    session.is_active = True
    session.trust_score = float(score)
    session.risk_level = "Low"
    access = _create_token({"sub": user.username, "trust_score": score})
    session.token_jti = jwt.decode(access, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])["jti"]
    db.add(AuditLog(user_id=user.id, event_type="MFA_VERIFIED", severity="info",
                    message="Login verification passed"))
    db.commit()

    return TokenResponse(
        access_token=access,
        token_type="bearer", username=user.username, trust_score=score, risk_level="Low",
        anomaly_detected=False, session_terminated=False, access_policy="Verified",
    )


@router.post("/logout")
def logout(authorization: str = Header(default=""), db: Session = Depends(get_db),
           current_user: User = Depends(get_current_user)):
    """End this sign-in on the server, not only in the browser."""
    claims = jwt.decode(authorization[7:], settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    jti = claims.get("jti")
    if not jti:          # token from before this change: revoke everything
        current_user.tokens_valid_after = datetime.now(timezone.utc) + timedelta(seconds=1)
    else:
        db.add(RevokedToken(jti=jti, expires_at=datetime.fromtimestamp(claims["exp"], timezone.utc)))
        db.query(ActiveSession).filter(ActiveSession.token_jti == jti).update({"is_active": False})
    db.commit()
    return {"message": "Signed out"}


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    """Register a new user and send email verification."""
    check_signups_open(db)
    check_password(payload.password, payload.username)

    if db.query(User).filter(
        (User.username == payload.username) | (User.email == payload.email)
    ).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username or email already taken",
        )

    # Create user (unverified)
    user = User(
        username        = payload.username,
        email           = payload.email,
        hashed_password = hash_password(payload.password),
        email_verified  = False,
    )
    db.add(user)
    db.flush()

    # Send verification email
    token = send_verification_email(to=payload.email, username=payload.username)
    if token:
        user.email_verify_token = token
        user.email_verify_expires = datetime.now(timezone.utc) + timedelta(hours=48)

    db.commit()

    return {
        "message": f"User '{payload.username}' created. Please check your email to verify your account.",
        "email_sent": token is not None,
    }


@router.get("/verify-email")
def verify_email(token: str = Query(...), db: Session = Depends(get_db)):
    """Verify a user's email address using the token from the verification link."""
    try:
        claims = decode_email_token(token)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification link.",
        )

    if claims.get("type") != "email_verify":
        raise HTTPException(status_code=400, detail="Invalid token type.")

    username = claims.get("sub")
    user = db.query(User).filter(User.username == username).first()

    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    if user.email_verified:
        return {"message": "Email already verified. You can log in."}

    user.email_verified = True
    user.email_verify_token = None
    user.email_verify_expires = None
    db.commit()

    return {"message": "Email verified successfully! You can now log in."}


@router.post("/resend-verification")
def resend_verification(payload: LoginRequest, db: Session = Depends(get_db)):
    """Resend the verification email for an unverified account."""
    user = db.query(User).filter(User.username == payload.username).first()

    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials.")

    if user.email_verified:
        return {"message": "Email is already verified."}

    token = send_verification_email(to=user.email, username=user.username)
    if token:
        user.email_verify_token = token
        user.email_verify_expires = datetime.now(timezone.utc) + timedelta(hours=48)
        db.commit()

    return {"message": "Verification email sent. Please check your inbox."}


@router.get("/me")
def get_me(user: User = Depends(get_current_user)):
    """Return the signed-in user's profile (token comes from the Authorization header)."""
    return {
        "id":             user.id,
        "username":       user.username,
        "email":          user.email,
        "is_active":      user.is_active,
        "email_verified": user.email_verified,
        "last_login":     user.last_login.isoformat() if user.last_login else None,
    }


# ── Phase 1: Atomic B2B Onboarding ────────────────────────────────────────────

def _slugify(name: str) -> str:
    import re
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug[:100] or "org"


@router.post("/signup", status_code=status.HTTP_201_CREATED)
def signup(payload: SignupRequest, request: Request, db: Session = Depends(get_db)):
    """
    Atomic B2B onboarding (Phase 1).

    In a single database transaction this:
      1. Creates the User (as org owner/admin).
      2. Creates the Organization (free tier).
      3. Records legal consent (tos_accepted_at + tos_accepted_ip).
      4. Provisions a Stripe Customer (best-effort; failure does not block signup).
      5. Assigns the 'owner' role via OrgMembership.
      6. Sends an email verification link.

    Everything in the DB is committed together — if any DB step fails, nothing persists.
    """
    check_signups_open(db)

    if not payload.accept_tos:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You must accept the Terms of Service to create an account.",
        )

    check_password(payload.password, payload.username)

    # Uniqueness checks
    if db.query(User).filter(
        (User.username == payload.username) | (User.email == payload.email)
    ).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="Username or email already taken")

    slug = _slugify(payload.org_name)
    base_slug, n = slug, 1
    while db.query(Organization).filter(Organization.slug == slug).first():
        n += 1
        slug = f"{base_slug}-{n}"

    client_ip = request.client.host if request.client else None
    now = datetime.now(timezone.utc)

    plan = (payload.plan or "free").lower()
    if plan not in ("free", "pro", "enterprise"):
        plan = "free"
    limits = {"free": (100, 1000), "pro": (10_000, 50_000), "enterprise": (-1, -1)}
    mau_limit, api_limit = limits[plan]

    try:
        # 1. User — the B2B owner is the trusted account creator (controls billing),
        #    so they're activated immediately; the workspace gate is domain verification.
        user = User(
            username        = payload.username,
            email           = payload.email,
            hashed_password = hash_password(payload.password),
            role            = UserRole.admin,        # org owner is an admin
            email_verified  = not settings.REQUIRE_EMAIL_VERIFICATION,
            tos_accepted_at = now,                    # 3. legal consent
            tos_accepted_ip = client_ip,
            last_ip         = client_ip,
        )
        db.add(user)
        db.flush()  # assigns user.id without committing

        # 2. Organization
        org = Organization(
            name      = payload.org_name,
            slug      = slug,
            domain    = (payload.domain or None),
            owner_id  = user.id,
            plan_tier = plan,
            mau_limit = mau_limit,
            api_limit = api_limit,
        )
        db.add(org)
        db.flush()

        # 5. Owner membership
        db.add(OrgMembership(user_id=user.id, org_id=org.id, role="owner"))

        # 4. Stripe customer (best-effort, inside the same flow)
        if settings.STRIPE_SECRET_KEY:
            try:
                import stripe
                stripe.api_key = settings.STRIPE_SECRET_KEY
                customer = stripe.Customer.create(
                    email=payload.email,
                    name=payload.org_name,
                    metadata={"org_slug": slug, "username": payload.username},
                )
                org.stripe_customer_id = customer.id
            except Exception:
                org.stripe_customer_id = None

        db.add(AuditLog(user_id=user.id, event_type="WORKSPACE_CREATED", severity="info",
                        message=f"Workspace '{payload.org_name}' created (plan={plan})",
                        ip_address=client_ip))
        db.commit()
        db.refresh(org)
        db.refresh(user)
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Signup failed: {e}")

    # The wizard can finish with this session; later sign-ins need a verified email.
    if settings.REQUIRE_EMAIL_VERIFICATION:
        link_token = send_verification_email(to=user.email, username=user.username)
        if link_token:
            user.email_verify_token = link_token
            user.email_verify_expires = datetime.now(timezone.utc) + timedelta(hours=48)
            db.commit()

    # Issue a session token so the onboarding wizard can continue authenticated.
    token = _create_token({"sub": user.username, "trust_score": settings.INITIAL_TRUST_SCORE})

    return {
        "message": "Workspace created.",
        "access_token": token,
        "token_type": "bearer",
        "username": user.username,
        "role": user.role.value,
        "user": {"id": user.id, "username": user.username, "email": user.email},
        "organization": {"id": org.id, "name": org.name, "slug": org.slug,
                         "domain": org.domain, "plan_tier": org.plan_tier,
                         "stripe_customer_id": org.stripe_customer_id},
        "tos_accepted_at": now.isoformat(),
    }


# ── Phase 1: Password Reset Loop ──────────────────────────────────────────────

@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    """
    Begin the password reset loop. Sends a 1-hour JWT reset link by email.

    Always returns the same response whether or not the email exists, to avoid
    leaking which emails are registered (account enumeration protection).
    """
    user = db.query(User).filter(User.email == payload.email).first()

    if user:
        token = send_password_reset_email(to=user.email, username=user.username)
        if token:
            user.password_reset_token = token
            user.password_reset_expires = datetime.now(timezone.utc) + timedelta(hours=1)
            db.commit()

    return {"message": "If an account exists for that email, a reset link has been sent."}


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    """
    Complete the password reset loop using the JWT token from the email link.

    On success the password is changed AND all existing sessions/JWTs are revoked
    (tokens_valid_after is bumped) so a leaked token can't keep an attacker in.
    """
    try:
        claims = decode_email_token(payload.token)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid or expired reset link.")

    if claims.get("type") != "password_reset":
        raise HTTPException(status_code=400, detail="Invalid token type.")

    check_password(payload.new_password)

    user = db.query(User).filter(User.username == claims.get("sub")).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    # Token must match the one we stored (single active reset link)
    if user.password_reset_token != payload.token:
        raise HTTPException(status_code=400, detail="This reset link is no longer valid.")

    user.hashed_password = hash_password(payload.new_password)
    user.password_reset_token = None
    user.password_reset_expires = None
    user.tokens_valid_after = datetime.now(timezone.utc)  # revoke all old sessions
    db.commit()

    return {"message": "Password reset successful. Please log in with your new password."}


# ── Employee self-service: change password ────────────────────────────────────

@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Change the signed-in user's password.

    Verifies the current password, sets the new one, and revokes all existing
    sessions/JWTs (tokens_valid_after) so other devices are signed out.
    """
    if not verify_password(payload.current_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    check_password(payload.new_password, current_user.username)

    current_user.hashed_password = hash_password(payload.new_password)
    current_user.tokens_valid_after = datetime.now(timezone.utc)

    # Deactivate all active sessions
    for s in db.query(ActiveSession).filter(
        ActiveSession.user_id == current_user.id,
        ActiveSession.is_active == True,
    ).all():
        s.is_active = False

    db.add(AuditLog(user_id=current_user.id, event_type="PASSWORD_CHANGED",
                    severity="warning", message="Password changed by user"))
    db.commit()

    return {"message": "Password changed. Please sign in again with your new password."}