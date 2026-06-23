# routes/whitelabel_routes.py — Whitelabel Branding API endpoints.
#
# Allows tenants to customise the hosted OAuth login page with their
# own branding: colors, logo, text, and custom domain.
#
# Now backed by the TenantBranding database table instead of in-memory dict.

import logging

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import Optional

from app.database import get_db
from app.models.branding import TenantBranding
from app.models.organization import Organization, OrgMembership
from app.services.storage_service import upload_file, delete_file
from app.utils.security import get_current_user

logger = logging.getLogger("trustguard.whitelabel")

router = APIRouter(prefix="/whitelabel", tags=["Whitelabel"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class BrandingUpdate(BaseModel):
    org_id: Optional[int] = None
    primary_color: Optional[str] = None
    accent_color: Optional[str] = None
    background_color: Optional[str] = None
    text_color: Optional[str] = None
    logo_url: Optional[str] = None
    company_name: Optional[str] = None
    login_title: Optional[str] = None
    login_subtitle: Optional[str] = None
    custom_domain: Optional[str] = None
    custom_css: Optional[str] = None
    theme: Optional[str] = None
    show_powered_by: Optional[bool] = None


# ── Helpers ───────────────────────────────────────────────────────────────────

def _get_user_org_id(db: Session, user_id: int) -> Optional[int]:
    """Get the primary org ID for a user."""
    membership = db.query(OrgMembership).filter(
        OrgMembership.user_id == user_id
    ).first()
    return membership.org_id if membership else None


def _get_or_create_branding(db: Session, org_id: int) -> TenantBranding:
    """Get existing branding or create a default one."""
    branding = db.query(TenantBranding).filter(
        TenantBranding.org_id == org_id
    ).first()

    if not branding:
        branding = TenantBranding(org_id=org_id, **TenantBranding.DEFAULTS)
        db.add(branding)
        db.commit()
        db.refresh(branding)

    return branding


def _branding_to_dict(branding: TenantBranding) -> dict:
    """Convert a TenantBranding model to a response dict."""
    return {
        "primary_color":    branding.primary_color,
        "accent_color":     branding.accent_color,
        "background_color": branding.background_color,
        "text_color":       branding.text_color,
        "logo_url":         branding.logo_url,
        "company_name":     branding.company_name,
        "login_title":      branding.login_title,
        "login_subtitle":   branding.login_subtitle,
        "custom_domain":    branding.custom_domain,
        "custom_css":       branding.custom_css,
        "theme":            branding.theme,
        "show_powered_by":  branding.show_powered_by,
    }


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/config")
def get_branding(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Get current whitelabel branding configuration from database."""
    org_id = _get_user_org_id(db, user.id)

    if not org_id:
        # Return defaults if user has no org
        return TenantBranding.DEFAULTS

    branding = _get_or_create_branding(db, org_id)
    return _branding_to_dict(branding)


@router.put("/config")
def update_branding(
    update: BrandingUpdate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Update whitelabel branding configuration in database."""
    org_id = update.org_id or _get_user_org_id(db, user.id)

    if not org_id:
        raise HTTPException(status_code=404, detail="No organization found. Create one first.")

    branding = _get_or_create_branding(db, org_id)

    # Apply updates
    for field, value in update.model_dump(exclude_unset=True, exclude={"org_id"}).items():
        if value is not None:
            setattr(branding, field, value)

    db.commit()
    db.refresh(branding)

    return {
        "status": "updated",
        "config": _branding_to_dict(branding),
    }


@router.post("/reset")
def reset_branding(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Reset branding to TrustGuard defaults."""
    org_id = _get_user_org_id(db, user.id)

    if not org_id:
        return {"status": "reset", "config": TenantBranding.DEFAULTS}

    branding = _get_or_create_branding(db, org_id)

    for field, value in TenantBranding.DEFAULTS.items():
        setattr(branding, field, value)

    db.commit()
    db.refresh(branding)

    return {"status": "reset", "config": _branding_to_dict(branding)}


@router.post("/upload-logo")
async def upload_logo(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Upload a custom logo for the whitelabel login page."""
    org_id = _get_user_org_id(db, user.id)
    if not org_id:
        raise HTTPException(status_code=404, detail="No organization found.")

    # Validate file type
    allowed_types = {"image/png", "image/jpeg", "image/svg+xml", "image/webp"}
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type: {file.content_type}. Allowed: {', '.join(allowed_types)}",
        )

    # Validate file size (max 2MB)
    content = await file.read()
    if len(content) > 2 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large. Maximum 2MB.")

    # Upload to S3
    url = upload_file(
        file_content=content,
        filename=file.filename or "logo.png",
        content_type=file.content_type,
        path_prefix=f"branding/{org_id}",
    )

    if not url:
        raise HTTPException(status_code=500, detail="Failed to upload logo.")

    # Delete old logo if it exists
    branding = _get_or_create_branding(db, org_id)
    if branding.logo_url:
        delete_file(branding.logo_url)

    # Update branding with new logo URL
    branding.logo_url = url
    db.commit()

    return {"status": "uploaded", "logo_url": url}
