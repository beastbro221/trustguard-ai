# models/organization.py — Multi-tenant B2B models.

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Boolean
from app.database import Base


class Organization(Base):
    __tablename__ = "organizations"

    id          = Column(Integer, primary_key=True, index=True)
    name        = Column(String(200), nullable=False)
    slug        = Column(String(100), nullable=False, unique=True, index=True)
    plan_tier   = Column(String(30), default="free")  # free | pro | enterprise
    owner_id    = Column(Integer, ForeignKey("users.id"), nullable=False)
    mau_limit   = Column(Integer, default=100)
    api_limit   = Column(Integer, default=1000)     # daily API call limit
    is_active   = Column(Boolean, default=True)
    created_at  = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class OrgMembership(Base):
    __tablename__ = "org_memberships"

    id      = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    org_id  = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    role    = Column(String(30), default="member")  # owner | admin | member
    joined_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class OrgUsageLog(Base):
    __tablename__ = "org_usage_logs"

    id       = Column(Integer, primary_key=True, index=True)
    org_id   = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    date     = Column(String(10), nullable=False)  # YYYY-MM-DD
    api_calls = Column(Integer, default=0)
    auth_events = Column(Integer, default=0)
    unique_users = Column(Integer, default=0)
