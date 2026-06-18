# models/webhook.py — Webhook endpoint registrations.

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Text
from app.database import Base


class WebhookEndpoint(Base):
    __tablename__ = "webhook_endpoints"

    id          = Column(Integer, primary_key=True, index=True)
    org_id      = Column(Integer, ForeignKey("organizations.id"), nullable=True, index=True)
    user_id     = Column(Integer, ForeignKey("users.id"), nullable=False)
    url         = Column(String(500), nullable=False)
    secret      = Column(String(128), nullable=False)   # HMAC signing key
    event_types = Column(Text, default="trust_score_changed,session_terminated,anomaly_detected,mfa_triggered")
    is_active   = Column(Boolean, default=True)
    created_at  = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    last_triggered = Column(DateTime, nullable=True)
    failure_count  = Column(Integer, default=0)
