# routes/whitelabel_routes.py — Whitelabel Branding API endpoints.
#
# Allows tenants to customise the hosted OAuth login page with their
# own branding: colors, logo, text, and custom domain.

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from typing import Optional
from app.utils.security import get_current_user

router = APIRouter(prefix="/whitelabel", tags=["Whitelabel"])

# ── In-memory branding config (production: database) ──────────────────────────

_BRANDING_STORE = {
    "primary_color": "#00b4d8",
    "accent_color": "#00e5a0",
    "background_color": "#080e1a",
    "text_color": "#e8f4ff",
    "logo_url": "",
    "company_name": "TrustGuard AI",
    "login_title": "Sign in to your account",
    "login_subtitle": "Zero Trust Identity — Continuously Verified",
    "custom_domain": "",
    "custom_css": "",
    "theme": "dark",
    "show_powered_by": True,
}


class BrandingUpdate(BaseModel):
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


@router.get("/config")
def get_branding(user=Depends(get_current_user)):
    """Get current whitelabel branding configuration."""
    return _BRANDING_STORE


@router.put("/config")
def update_branding(update: BrandingUpdate, user=Depends(get_current_user)):
    """Update whitelabel branding configuration."""
    for field, value in update.dict(exclude_unset=True).items():
        if value is not None:
            _BRANDING_STORE[field] = value
    return {
        "status": "updated",
        "config": _BRANDING_STORE,
    }


@router.post("/reset")
def reset_branding(user=Depends(get_current_user)):
    """Reset branding to TrustGuard defaults."""
    _BRANDING_STORE.update({
        "primary_color": "#00b4d8",
        "accent_color": "#00e5a0",
        "background_color": "#080e1a",
        "text_color": "#e8f4ff",
        "logo_url": "",
        "company_name": "TrustGuard AI",
        "login_title": "Sign in to your account",
        "login_subtitle": "Zero Trust Identity — Continuously Verified",
        "custom_domain": "",
        "custom_css": "",
        "theme": "dark",
        "show_powered_by": True,
    })
    return {"status": "reset", "config": _BRANDING_STORE}
