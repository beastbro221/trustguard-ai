# routes/mfa.py — MFA enrollment and verification endpoints.

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.mfa import MFAEnrollment
from app.services.mfa import generate_enrollment, verify_code
from app.utils.security import get_current_user

router = APIRouter(prefix="/mfa", tags=["MFA"])


class VerifyRequest(BaseModel):
    code: str


@router.post("/enroll")
def enroll_mfa(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Generate MFA enrollment — returns secret + QR provisioning URI."""
    existing = db.query(MFAEnrollment).filter(
        MFAEnrollment.user_id == current_user.id
    ).first()

    if existing and existing.is_verified:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="MFA is already enrolled and verified",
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
    """Disable MFA for the current user."""
    enrollment = db.query(MFAEnrollment).filter(
        MFAEnrollment.user_id == current_user.id
    ).first()

    if not enrollment:
        raise HTTPException(status_code=404, detail="MFA not enrolled")

    db.delete(enrollment)
    db.commit()
    return {"message": "MFA disabled"}
