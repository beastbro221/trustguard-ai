# models/organization.py — Multi-tenant B2B models.
#
# Organization: the billing/tenant entity.
# OrgMembership: user ↔ org association with roles.
# OrgUsageLog: daily usage tracking for billing enforcement.

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Boolean
from app.database import Base


class Organization(Base):
    __tablename__ = "organizations"

    id          = Column(Integer, primary_key=True, index=True)
    name        = Column(String(200), nullable=False)
    slug        = Column(String(100), nullable=False, unique=True, index=True)
    domain      = Column(String(200), nullable=True, index=True)   # company domain (Phase: wizard)
    domain_verified = Column(Boolean, default=False)
    plan_tier   = Column(String(30), default="free")  # free | pro | enterprise
    owner_id    = Column(Integer, ForeignKey("users.id"), nullable=False)
    mau_limit   = Column(Integer, default=100)
    api_limit   = Column(Integer, default=1000)     # daily API call limit
    is_active   = Column(Boolean, default=True)
    created_at  = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    # ── Billing (Phase 5) ─────────────────────────────────────────────────────
    billing_provider       = Column(String(20), default="stripe")  # stripe | razorpay
    # Stripe
    stripe_customer_id     = Column(String(100), nullable=True, unique=True, index=True)
    stripe_subscription_id = Column(String(100), nullable=True)
    subscription_status    = Column(String(30), default="inactive")
    # active | past_due | canceled | inactive | trialing
    current_period_end     = Column(DateTime, nullable=True)
    # Razorpay
    razorpay_customer_id     = Column(String(100), nullable=True, index=True)
    razorpay_subscription_id = Column(String(100), nullable=True)

    # ── Kill switch (Phase 3 — superadmin) ────────────────────────────────────
    is_suspended    = Column(Boolean, default=False)
    suspended_reason = Column(String(255), nullable=True)
    suspended_at    = Column(DateTime, nullable=True)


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
