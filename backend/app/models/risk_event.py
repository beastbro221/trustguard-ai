# models/risk_event.py — MVP risk events / alerts.
#
# Backs the Alerts feature: suspicious_login, new_device, new_country.

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text
from app.database import Base


class RiskEvent(Base):
    """A risk event / alert raised during a login risk assessment, with triage state."""
    __tablename__ = "risk_events"

    id         = Column(Integer, primary_key=True, index=True)
    user_id    = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    risk_type  = Column(String(40), nullable=False, index=True)  # suspicious_login | new_device | new_country | threat_intel
    severity   = Column(String(16), default="medium")            # low | medium | high | critical
    message    = Column(Text, nullable=True)
    trust_score = Column(Integer, nullable=True)
    timestamp  = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)

    # ── Incident triage (Incident Response Center) ────────────────────────────
    status          = Column(String(16), default="open", index=True)  # open | assigned | escalated | resolved | suppressed
    assignee_id     = Column(Integer, ForeignKey("users.id"), nullable=True)
    resolution_note = Column(Text, nullable=True)
    resolved_at     = Column(DateTime, nullable=True)
    updated_at      = Column(DateTime, default=lambda: datetime.now(timezone.utc),
                            onupdate=lambda: datetime.now(timezone.utc))
