# routes/mfa.py — MFA enrollment and verification endpoints.

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.mfa import MFAEnrollment, MFABackupCode
from app.services.mfa import (
    generate_enrollment,
    verify_code,
    generate_backup_codes,
    verify_backup_code,
)
from app.utils.security import get_current_user

router = APIRouter(prefix="/mfa", tags=["MFA"])


class VerifyRequest(BaseModel):
    code: str


@router.post("/enroll")
def enroll_mfa(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """
    Generate MFA enrollment — returns secret + QR provisioning URI.

    If MFA is already verified, the caller must supply their current TOTP code
    via /mfa/re-enroll-confirm to prevent a stolen token from silently replacing
    the secret.  New enrollments (never verified) proceed without a code.
    """
    existing = db.query(MFAEnrollment).filter(
        MFAEnrollment.user_id == current_user.id
    ).first()

    if existing and existing.is_verified:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="MFA is already enrolled. Use POST /mfa/re-enroll-confirm with your current TOTP code to replace it.",
        )

    enrollment = generate_enrollment()

    if existing:
        existing.totp_secret = enrollment["secret"]
        existing.is_verified = False
        existing.enrolled_at = datetime.now(timezone.utc)
    else:
        db.add(MFAEnrollment(
            user_id=current_user.id,
            totp_secret=enrollment["secret"],
        ))
    db.commit()

    return {
        "provisioning_uri": enrollment["provisioning_uri"],
        "qr_data": enrollment["qr_data"],
        "message": "Scan the QR code with your authenticator app, then verify with a code.",
    }


@router.post("/verify")
def verify_mfa(
    body: VerifyRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Verify a TOTP code to complete enrollment or step-up auth."""
    enrollment = db.query(MFAEnrollment).filter(
        MFAEnrollment.user_id == current_user.id
    ).first()

    if not enrollment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="MFA not enrolled — call /mfa/enroll first",
        )

    if not verify_code(enrollment.totp_secret, body.code):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid MFA code",
        )

    enrollment.is_verified = True
    enrollment.last_used = datetime.now(timezone.utc)
    db.commit()

    return {"verified": True, "message": "MFA verification successful"}


class ReEnrollConfirmRequest(BaseModel):
    current_code: str  # existing TOTP code to prove ownership


@router.post("/re-enroll-confirm")
def re_enroll_confirm(
    body: ReEnrollConfirmRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """
    Replace an existing verified TOTP secret.
    Caller must prove ownership by supplying the current TOTP code first.
    Returns a new provisioning URI to scan; must be confirmed via /mfa/verify.
    """
    existing = db.query(MFAEnrollment).filter(
        MFAEnrollment.user_id == current_user.id
    ).first()

    if not existing or not existing.is_verified:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No verified MFA to replace. Use /mfa/enroll instead.",
        )

    if not verify_code(existing.totp_secret, body.current_code):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid current TOTP code",
        )

    from app.services.mfa import generate_enrollment as _gen_enroll
    new_enrollment = _gen_enroll()
    existing.totp_secret = new_enrollment["secret"]
    existing.is_verified = False
    existing.enrolled_at = datetime.now(timezone.utc)
    db.commit()

    return {
        "provisioning_uri": new_enrollment["provisioning_uri"],
        "qr_data": new_enrollment["qr_data"],
        "message": "New secret generated. Scan the QR code and confirm with /mfa/verify.",
    }


@router.get("/status")
def mfa_status(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Check if current user has MFA enabled."""
    enrollment = db.query(MFAEnrollment).filter(
        MFAEnrollment.user_id == current_user.id
    ).first()

    return {
        "enrolled": enrollment is not None,
        "verified": enrollment.is_verified if enrollment else False,
        "enrolled_at": enrollment.enrolled_at.isoformat() if enrollment else None,
        "last_used": enrollment.last_used.isoformat() if enrollment and enrollment.last_used else None,
    }


@router.delete("/disable")
def disable_mfa(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Disable MFA for the current user — requires the current TOTP code as confirmation."""
    raise HTTPException(
        status_code=status.HTTP_405_METHOD_NOT_ALLOWED,
        detail="Use DELETE /mfa/disable-confirm with your current TOTP code to disable MFA.",
    )


class DisableMfaRequest(BaseModel):
    code: str  # current TOTP code or a backup code


@router.post("/disable-confirm")
def disable_mfa_confirmed(
    body: DisableMfaRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Disable MFA — caller must supply their current TOTP code to confirm."""
    enrollment = db.query(MFAEnrollment).filter(
        MFAEnrollment.user_id == current_user.id
    ).first()

    if not enrollment:
        raise HTTPException(status_code=404, detail="MFA not enrolled")

    if not verify_code(enrollment.totp_secret, body.code):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid MFA code — provide your current TOTP code to confirm",
        )

    db.delete(enrollment)
    db.commit()
    return {"message": "MFA disabled"}


# ── Phase 1: Backup recovery codes ────────────────────────────────────────────

class BackupCodeVerifyRequest(BaseModel):
    code: str


@router.post("/backup-codes/generate")
def generate_recovery_codes(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """
    Generate 10 single-use recovery codes (Phase 1).

    Any previously issued (unused) codes are invalidated. The plaintext codes are
    returned ONCE here — only salted SHA-256 hashes are stored server-side.
    """
    enrollment = db.query(MFAEnrollment).filter(
        MFAEnrollment.user_id == current_user.id
    ).first()
    if not enrollment or not enrollment.is_verified:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verify TOTP MFA before generating backup codes",
        )

    # Invalidate old codes
    db.query(MFABackupCode).filter(
        MFABackupCode.user_id == current_user.id
    ).delete()

    generated = generate_backup_codes(10)
    for item in generated:
        db.add(MFABackupCode(user_id=current_user.id, code_hash=item["hash"]))
    db.commit()

    return {
        "codes": [g["code"] for g in generated],
        "count": len(generated),
        "message": "Store these codes securely. Each works once and won't be shown again.",
    }


@router.get("/backup-codes/status")
def backup_codes_status(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Return how many unused recovery codes remain."""
    total = db.query(MFABackupCode).filter(
        MFABackupCode.user_id == current_user.id
    ).count()
    remaining = db.query(MFABackupCode).filter(
        MFABackupCode.user_id == current_user.id,
        MFABackupCode.is_used == False,
    ).count()
    return {"total": total, "remaining": remaining, "generated": total > 0}


@router.post("/backup-codes/verify")
def verify_recovery_code(
    body: BackupCodeVerifyRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Consume a single-use recovery code (MFA fallback when TOTP/key unavailable)."""
    unused = db.query(MFABackupCode).filter(
        MFABackupCode.user_id == current_user.id,
        MFABackupCode.is_used == False,
    ).all()

    for record in unused:
        if verify_backup_code(record.code_hash, body.code):
            record.is_used = True
            record.used_at = datetime.now(timezone.utc)
            db.commit()
            remaining = sum(1 for r in unused if not r.is_used)
            return {"verified": True, "remaining": remaining}

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or already-used recovery code",
    )


# ── Phase 2: Email OTP ────────────────────────────────────────────────────────

import hashlib as _hashlib
import secrets as _secrets
from datetime import timedelta as _timedelta
from app.services.email_service import send_email_otp


def _hash_otp(code: str) -> str:
    from app.config import settings as _s
    return _hashlib.sha256(f"{_s.SECRET_KEY}:{code}".encode()).hexdigest()


class EmailOtpVerifyRequest(BaseModel):
    code: str


@router.post("/email/send")
def send_email_otp_code(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """Generate and email a 6-digit one-time code to the current user."""
    code = f"{_secrets.randbelow(1_000_000):06d}"
    current_user.email_otp_code = _hash_otp(code)
    current_user.email_otp_expires = datetime.now(timezone.utc) + _timedelta(minutes=10)
    db.commit()
    sent = send_email_otp(current_user.email, code)
    return {"message": f"Verification code sent to {current_user.email}.", "email_sent": sent}


@router.post("/email/verify")
def verify_email_otp_code(
    body: EmailOtpVerifyRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Verify the emailed OTP code."""
    if not current_user.email_otp_code or not current_user.email_otp_expires:
        raise HTTPException(status_code=400, detail="No code requested. Request one first.")
    expires = current_user.email_otp_expires
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Code expired. Request a new one.")
    if _hash_otp(body.code.strip()) != current_user.email_otp_code:
        raise HTTPException(status_code=401, detail="Invalid code.")
    current_user.email_otp_code = None
    current_user.email_otp_expires = None
    db.commit()
    return {"verified": True, "method": "email_otp"}
