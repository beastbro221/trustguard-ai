# models/oauth_app.py — OAuth 2.0 / OIDC client application + authorization code models.
#
# Two tables:
#   OAuthApp  — registered client apps (client_id, hashed secret, redirect URIs, approval status)
#   OAuthCode — short-lived single-use authorization codes (10-minute TTL)
#
# SaaS approval workflow:
#   Any user can register an app → status = "pending"
#   Admin approves → status = "approved" (credentials become active)
#   Admin rejects  → status = "rejected"

import json
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class OAuthApp(Base):
    """Registered OAuth 2.0 / OIDC client application."""

    __tablename__ = "oauth_apps"

    id                 = Column(Integer, primary_key=True, index=True)
    name               = Column(String(128), nullable=False)
    description        = Column(Text, nullable=True)
    client_id          = Column(String(64),  unique=True, index=True, nullable=False)
    client_secret_hash = Column(String(256), nullable=False)
    redirect_uris_json = Column(Text, nullable=False)
    scopes             = Column(String(256), default="openid profile trust_score")
    owner_id           = Column(Integer, ForeignKey("users.id"), nullable=False)
    # SaaS approval: pending → approved | rejected
    approval_status    = Column(String(16), default="pending", nullable=False)
    approved_by        = Column(Integer, ForeignKey("users.id"), nullable=True)
    is_active          = Column(Boolean, default=True)
    created_at         = Column(DateTime(timezone=True), server_default=func.now())
    updated_at         = Column(DateTime(timezone=True), server_default=func.now(),
                                onupdate=func.now())

    owner    = relationship("User", foreign_keys=[owner_id],    backref="oauth_apps")
    approver = relationship("User", foreign_keys=[approved_by], backref="approved_apps")
    codes    = relationship("OAuthCode", back_populates="app", cascade="all, delete-orphan")

    @property
    def redirect_uris(self) -> list:
        try:
            return json.loads(self.redirect_uris_json or "[]")
        except Exception:
            return []

    def __repr__(self) -> str:
        return f"<OAuthApp id={self.id} name={self.name} status={self.approval_status}>"


class OAuthCode(Base):
    """Short-lived authorization code — single-use, 10-minute TTL."""

    __tablename__ = "oauth_codes"

    id           = Column(Integer, primary_key=True, index=True)
    code         = Column(String(128), unique=True, index=True, nullable=False)
    app_id       = Column(Integer, ForeignKey("oauth_apps.id"), nullable=False)
    user_id      = Column(Integer, ForeignKey("users.id"),      nullable=False)
    scope        = Column(String(256), default="openid profile trust_score")
    redirect_uri = Column(String(512), nullable=False)
    state        = Column(String(256), nullable=True)
    expires_at   = Column(DateTime(timezone=True), nullable=False)
    used         = Column(Boolean, default=False)
    created_at   = Column(DateTime(timezone=True), server_default=func.now())

    app  = relationship("OAuthApp", back_populates="codes")
    user = relationship("User")

    def __repr__(self) -> str:
        return f"<OAuthCode id={self.id} app_id={self.app_id} used={self.used}>"
