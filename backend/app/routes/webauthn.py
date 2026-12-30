# routes/webauthn.py — FIDO2 / WebAuthn enrollment & authentication (Phase 1).
#
# Phishing-resistant MFA endpoints:
#   POST /api/v1/webauthn/register/begin    — get attestation options
#   POST /api/v1/webauthn/register/complete — verify & store credential
#   GET  /api/v1/webauthn/credentials       — list registered security keys
#   DELETE /api/v1/webauthn/credentials/{id}— remove a security key
#   POST /api/v1/webauthn/authenticate/begin    — get assertion options
#   POST /api/v1/webauthn/authenticate/complete — verify assertion (step-up)

import base64
import hashlib
import hmac
from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import Optional

from app.config import settings
from app.database import get_db
from app.models.user import AuditLog, User
from app.routes.auth import LoginRequest, TokenResponse, _sign_in
from app.routes.geofence import Location
from app.models.mfa import WebAuthnCredential, WebAuthnChallenge
from app.services import webauthn_service as wa
from app.utils.security import get_current_user

router = APIRouter(prefix="/webauthn", tags=["WebAuthn / FIDO2"])


class CompleteRequest(BaseModel):
    credential: dict
    device_label: Optional[str] = "Security Key"


class AuthCompleteRequest(BaseModel):
    credential: dict


def _ensure_available():
    if not wa.is_available():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="WebAuthn is not enabled on this server (install the 'webauthn' package).",
        )


def _store_challenge(db: Session, user_id: int, challenge: str, purpose: str):
    # Clear stale challenges for this user/purpose
    db.query(WebAuthnChallenge).filter(
        WebAuthnChallenge.user_id == user_id,
        WebAuthnChallenge.purpose == purpose,
    ).delete()
    db.add(WebAuthnChallenge(
        user_id=user_id,
        challenge=challenge,
        purpose=purpose,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
    ))
    db.commit()


def _pop_challenge(db: Session, user_id: int, purpose: str) -> str:
    rec = db.query(WebAuthnChallenge).filter(
        WebAuthnChallenge.user_id == user_id,
        WebAuthnChallenge.purpose == purpose,
    ).order_by(WebAuthnChallenge.created_at.desc()).first()
    if not rec:
        raise HTTPException(status_code=400, detail="No active WebAuthn challenge. Begin again.")
    expires = rec.expires_at if rec.expires_at.tzinfo else rec.expires_at.replace(tzinfo=timezone.utc)
    if expires < datetime.now(timezone.utc):
        db.delete(rec)
        db.commit()
        raise HTTPException(status_code=400, detail="WebAuthn challenge expired. Begin again.")
    challenge = rec.challenge
    db.delete(rec)
    db.commit()
    return challenge


# ── Registration ──────────────────────────────────────────────────────────────

@router.post("/register/begin")
def register_begin(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """Return attestation options for registering a new security key."""
    _ensure_available()
    existing = db.query(WebAuthnCredential).filter(
        WebAuthnCredential.user_id == current_user.id
    ).all()
    result = wa.begin_registration(
        user_id=current_user.id,
        username=current_user.username,
        existing_cred_ids=[c.credential_id for c in existing],
    )
    _store_challenge(db, current_user.id, result["challenge"], "register")
    return result["options"]


@router.post("/register/complete")
def register_complete(
    body: CompleteRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Verify the attestation response and persist the credential."""
    _ensure_available()
    challenge = _pop_challenge(db, current_user.id, "register")

    try:
        verified = wa.finish_registration(body.credential, challenge)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"WebAuthn registration failed: {e}")

    if db.query(WebAuthnCredential).filter(
        WebAuthnCredential.credential_id == verified["credential_id"]
    ).first():
        raise HTTPException(status_code=409, detail="This security key is already registered.")

    cred = WebAuthnCredential(
        user_id=current_user.id,
        credential_id=verified["credential_id"],
        public_key=verified["public_key"],
        sign_count=verified["sign_count"],
        transports=verified["transports"],
        device_label=body.device_label or "Security Key",
    )
    db.add(cred)
    db.commit()
    db.refresh(cred)

    return {
        "id": cred.id,
        "device_label": cred.device_label,
        "registered_at": cred.created_at.isoformat(),
        "message": "Security key registered.",
    }


@router.get("/credentials")
def list_credentials(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """List the current user's registered FIDO2 security keys."""
    creds = db.query(WebAuthnCredential).filter(
        WebAuthnCredential.user_id == current_user.id
    ).all()
    return [
        {
            "id": c.id,
            "device_label": c.device_label,
            "transports": c.transports.split(",") if c.transports else [],
            "created_at": c.created_at.isoformat(),
            "last_used": c.last_used.isoformat() if c.last_used else None,
        }
        for c in creds
    ]


@router.delete("/credentials/{cred_id}")
def delete_credential(
    cred_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Remove a registered security key."""
    cred = db.query(WebAuthnCredential).filter(
        WebAuthnCredential.id == cred_id,
        WebAuthnCredential.user_id == current_user.id,
    ).first()
    if not cred:
        raise HTTPException(status_code=404, detail="Credential not found")
    db.delete(cred)
    db.commit()
    return {"message": "Security key removed"}


# ── Authentication (step-up) ──────────────────────────────────────────────────

@router.post("/authenticate/begin")
def authenticate_begin(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """Return assertion options for verifying with a registered security key."""
    _ensure_available()
    creds = db.query(WebAuthnCredential).filter(
        WebAuthnCredential.user_id == current_user.id
    ).all()
    if not creds:
        raise HTTPException(status_code=404, detail="No registered security keys")

    result = wa.begin_authentication([c.credential_id for c in creds])
    _store_challenge(db, current_user.id, result["challenge"], "authenticate")
    return result["options"]


@router.post("/authenticate/complete")
def authenticate_complete(
    body: AuthCompleteRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Verify an assertion response, updating the credential's signature counter."""
    _ensure_available()
    challenge = _pop_challenge(db, current_user.id, "authenticate")

    raw_id = body.credential.get("id") or body.credential.get("rawId")
    cred = db.query(WebAuthnCredential).filter(
        WebAuthnCredential.user_id == current_user.id,
        WebAuthnCredential.credential_id == raw_id,
    ).first()
    if not cred:
        raise HTTPException(status_code=404, detail="Unknown security key")

    try:
        result = wa.finish_authentication(
            credential=body.credential,
            expected_challenge_b64=challenge,
            public_key_b64=cred.public_key,
            current_sign_count=cred.sign_count,
        )
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"WebAuthn authentication failed: {e}")

    cred.sign_count = result["new_sign_count"]
    cred.last_used = datetime.now(timezone.utc)
    db.commit()

    return {"verified": True, "method": "webauthn"}


# ── Passwordless sign-in ──────────────────────────────────────────────────────

class LoginBegin(BaseModel):
    username: str


class LoginComplete(BaseModel):
    username: str
    credential: dict
    timezone: Optional[str] = None
    location: Optional[Location] = None


def _account(db: Session, name: str):
    return db.query(User).filter((User.username == name) | (User.email == name)).first()


@router.post("/login/begin")
def login_begin(body: LoginBegin, db: Session = Depends(get_db)):
    _ensure_available()
    user = _account(db, body.username)
    ids = [c.credential_id for c in db.query(WebAuthnCredential).filter(
        WebAuthnCredential.user_id == user.id)] if user else []
    # Unknown names get a made-up key, so this does not reveal who has an account.
    fake = base64.urlsafe_b64encode(hmac.new(
        settings.SECRET_KEY.encode(), body.username.lower().encode(), hashlib.sha256).digest()).decode().rstrip("=")
    result = wa.begin_authentication(ids or [fake], require_verification=True)
    if ids:
        _store_challenge(db, user.id, result["challenge"], "login")
    return result["options"]


@router.post("/login/complete", response_model=TokenResponse)
def login_complete(body: LoginComplete, request: Request, db: Session = Depends(get_db)):
    _ensure_available()
    failed = HTTPException(status_code=401, detail="Passkey sign-in failed. Try again or use your password.")
    user = _account(db, body.username)
    cred = user and db.query(WebAuthnCredential).filter(
        WebAuthnCredential.user_id == user.id,
        WebAuthnCredential.credential_id == body.credential.get("id")).first()
    if not cred:
        raise failed
    try:
        challenge = _pop_challenge(db, user.id, "login")       # one use only
        result = wa.finish_authentication(body.credential, challenge, cred.public_key,
                                          cred.sign_count, require_verification=True)
    except Exception:
        db.add(AuditLog(user_id=user.id, event_type="PASSKEY_FAILED", severity="warning",
                        message="Passkey verification failed"))
        db.commit()
        raise failed
    cred.sign_count = result["new_sign_count"]
    cred.last_used = datetime.now(timezone.utc)
    db.commit()
    # Same quarantine, geo-fence and risk checks as a password sign-in.
    data = LoginRequest(username=user.username, password="", timezone=body.timezone, location=body.location)
    return _sign_in(data, request, db, passkey_user=user)
