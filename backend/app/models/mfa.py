# models/mfa.py — MFA enrollment model.

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey
from app.database import Base


class MFAEnrollment(Base):
    __tablename__ = "mfa_enrollments"

    id          = Column(Integer, primary_key=True, index=True)
    user_id     = Column(Integer, ForeignKey("users.id"), nullable=False, unique=True, index=True)
    totp_secret = Column(String(64), nullable=False)
    is_verified = Column(Boolean, default=False)
    enrolled_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    last_used   = Column(DateTime, nullable=True)
