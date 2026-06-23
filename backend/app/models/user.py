# models/user.py — ORM models for users, active sessions, and audit events.
# Three tables power the entire TrustGuard security fabric.

from sqlalchemy import (
    Boolean, Column, DateTime, Float, ForeignKey,
    Integer, String, Text, Enum
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum

from app.database import Base


class UserRole(str, enum.Enum):
    admin   = "admin"
    analyst = "analyst"
    user    = "user"


class User(Base):
    """Platform user. Passwords stored as bcrypt hashes — never plaintext."""

    __tablename__ = "users"

    id               = Column(Integer, primary_key=True, index=True)
    username         = Column(String(64), unique=True, index=True, nullable=False)
    email            = Column(String(128), unique=True, index=True, nullable=False)
    hashed_password  = Column(String(256), nullable=False)
    role             = Column(Enum(UserRole), default=UserRole.user, nullable=False)
    is_active        = Column(Boolean, default=True)
    is_superadmin    = Column(Boolean, default=False)  # Platform owner (Phase 3)
    is_quarantined   = Column(Boolean, default=False)  # SOC isolation (Analyst panel)
    failed_attempts  = Column(Integer, default=0)   # reset on successful login
    last_ip          = Column(String(64), nullable=True)
    created_at       = Column(DateTime(timezone=True), server_default=func.now())
    last_login       = Column(DateTime(timezone=True), nullable=True)

    # ── Email verification (Phase 2) ─────────────────────────────────────────
    email_verified       = Column(Boolean, default=False)
    email_verify_token   = Column(String(256), nullable=True)
    email_verify_expires = Column(DateTime(timezone=True), nullable=True)

    # ── Password reset (Phase 1) ─────────────────────────────────────────────
    password_reset_token   = Column(String(256), nullable=True)
    password_reset_expires = Column(DateTime(timezone=True), nullable=True)

    # ── Email OTP MFA (Phase 2) ──────────────────────────────────────────────
    email_otp_code    = Column(String(128), nullable=True)
    email_otp_expires = Column(DateTime(timezone=True), nullable=True)

    # ── Session revocation (Phase 1 — offboarding) ───────────────────────────
    # JWTs issued before this timestamp are rejected. Set on offboarding/logout-all.
    tokens_valid_after = Column(DateTime(timezone=True), nullable=True)

    # ── Legal consent tracking (Phase 6) ─────────────────────────────────────
    tos_accepted_at = Column(DateTime(timezone=True), nullable=True)
    tos_accepted_ip = Column(String(64), nullable=True)

    # Relationships
    sessions    = relationship("ActiveSession", back_populates="user", cascade="all, delete-orphan")
    audit_logs  = relationship("AuditLog", back_populates="user", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<User id={self.id} username={self.username} role={self.role}>"


class ActiveSession(Base):
    """Tracks live sessions and their current trust score."""

    __tablename__ = "active_sessions"

    id              = Column(Integer, primary_key=True, index=True)
    user_id         = Column(Integer, ForeignKey("users.id"), nullable=False)
    token_jti       = Column(String(128), unique=True, index=True)  # JWT ID for revocation
    trust_score     = Column(Float, default=100.0)
    risk_level      = Column(String(16), default="Low")
    ip_address      = Column(String(64), nullable=True)
    device          = Column(String(120), nullable=True)  # "Chrome on Windows" (MVP)
    country         = Column(String(64), nullable=True)    # IP-derived country (MVP)
    anomaly_score   = Column(Float, default=0.0)           # Isolation Forest score (explainability)
    factors_json    = Column(Text, nullable=True)          # JSON breakdown of risk factors
    is_active       = Column(Boolean, default=True)
    anomaly_count   = Column(Integer, default=0)
    created_at      = Column(DateTime(timezone=True), server_default=func.now())
    updated_at      = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    user = relationship("User", back_populates="sessions")

    def __repr__(self) -> str:
        return f"<Session id={self.id} user_id={self.user_id} score={self.trust_score}>"


class AuditLog(Base):
    """Immutable event log. Every security-relevant action gets recorded here."""

    __tablename__ = "audit_logs"

    id         = Column(Integer, primary_key=True, index=True)
    user_id    = Column(Integer, ForeignKey("users.id"), nullable=True)
    event_type = Column(String(64), nullable=False, index=True)
    severity   = Column(String(16), default="info")  # info | warning | critical
    message    = Column(Text, nullable=False)
    ip_address = Column(String(64), nullable=True)
    event_metadata   = Column(Text, nullable=True)          # JSON string for extra context
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="audit_logs")

    def __repr__(self) -> str:
        return f"<AuditLog id={self.id} event={self.event_type} severity={self.severity}>"