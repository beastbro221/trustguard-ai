# models/tenant_settings.py — Per-tenant (organization) security configuration.
#
# Backs the Admin portal's Risk Configuration: org-wide MFA enforcement,
# the trust-score policy builder, and geo-fencing rules.

import json
from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Text
from app.database import Base


class TenantSettings(Base):
    __tablename__ = "tenant_settings"

    id        = Column(Integer, primary_key=True, index=True)
    org_id    = Column(Integer, ForeignKey("organizations.id"), unique=True, nullable=False, index=True)

    # Workspace-wide MFA enforcement
    require_mfa = Column(Boolean, default=False)

    # Risk policy thresholds (admin-defined adaptive response)
    # Below mfa_threshold  -> require step-up MFA
    # Below block_threshold -> terminate session
    mfa_threshold   = Column(Integer, default=75)
    block_threshold = Column(Integer, default=50)

    # Geo-fencing
    geo_mode      = Column(String(10), default="off")        # off | allow | block
    geo_countries = Column(Text, default="[]")               # JSON list of ISO codes

    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc),
                        onupdate=lambda: datetime.now(timezone.utc))

    DEFAULTS = {
        "require_mfa": False,
        "mfa_threshold": 75,
        "block_threshold": 50,
        "geo_mode": "off",
        "geo_countries": [],
    }

    def to_dict(self) -> dict:
        try:
            countries = json.loads(self.geo_countries or "[]")
        except Exception:
            countries = []
        return {
            "require_mfa": self.require_mfa,
            "mfa_threshold": self.mfa_threshold,
            "block_threshold": self.block_threshold,
            "geo_mode": self.geo_mode,
            "geo_countries": countries,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
