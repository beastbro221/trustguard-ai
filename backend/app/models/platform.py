# models/platform.py — Platform-level config + sales leads (Phase 0).

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text
from app.database import Base


class PlatformSettings(Base):
    """Singleton platform configuration (Super Admin)."""
    __tablename__ = "platform_settings"

    id                  = Column(Integer, primary_key=True, index=True)
    platform_name       = Column(String(120), default="TrustGuard AI")
    support_email       = Column(String(160), default="support@trustguard.ai")
    allow_signups       = Column(Boolean, default=True)
    default_plan        = Column(String(30), default="free")
    maintenance_mode    = Column(Boolean, default=False)
    announcement        = Column(Text, nullable=True)
    updated_at          = Column(DateTime, default=lambda: datetime.now(timezone.utc),
                                 onupdate=lambda: datetime.now(timezone.utc))


class ContactLead(Base):
    """A 'Contact Sales' submission from the public site."""
    __tablename__ = "contact_leads"

    id         = Column(Integer, primary_key=True, index=True)
    name       = Column(String(160), nullable=False)
    email      = Column(String(160), nullable=False)
    company    = Column(String(160), nullable=True)
    message    = Column(Text, nullable=True)
    status     = Column(String(20), default="new")   # new | contacted | closed
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
