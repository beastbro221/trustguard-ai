# models/branding.py — Persistent tenant branding configuration.
#
# Replaces the in-memory _BRANDING_STORE dict so custom logos,
# colors, and themes survive server restarts.

from datetime import datetime, timezone
from sqlalchemy import (
    Boolean, Column, DateTime, ForeignKey,
    Integer, String, Text,
)
from sqlalchemy.sql import func
from app.database import Base


class TenantBranding(Base):
    """Per-organization whitelabel branding settings."""

    __tablename__ = "tenant_branding"

    id               = Column(Integer, primary_key=True, index=True)
    org_id           = Column(
        Integer,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )

    # Colors
    primary_color    = Column(String(20), default="#00b4d8")
    accent_color     = Column(String(20), default="#00e5a0")
    background_color = Column(String(20), default="#080e1a")
    text_color       = Column(String(20), default="#e8f4ff")

    # Branding assets
    logo_url         = Column(String(500), default="")
    company_name     = Column(String(200), default="TrustGuard AI")
    login_title      = Column(String(200), default="Sign in to your account")
    login_subtitle   = Column(String(300), default="Zero Trust Identity — Continuously Verified")

    # Theme & customisation
    custom_domain    = Column(String(200), default="")
    custom_css       = Column(Text, default="")
    theme            = Column(String(20), default="dark")
    show_powered_by  = Column(Boolean, default=True)

    # Timestamps
    created_at       = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at       = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # ── Default values (class constant for reset) ────────────────────────────
    DEFAULTS = {
        "primary_color":    "#00b4d8",
        "accent_color":     "#00e5a0",
        "background_color": "#080e1a",
        "text_color":       "#e8f4ff",
        "logo_url":         "",
        "company_name":     "TrustGuard AI",
        "login_title":      "Sign in to your account",
        "login_subtitle":   "Zero Trust Identity — Continuously Verified",
        "custom_domain":    "",
        "custom_css":       "",
        "theme":            "dark",
        "show_powered_by":  True,
    }
