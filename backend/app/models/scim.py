from sqlalchemy import Boolean, Column, ForeignKey, Integer, String

from app.database import Base


class ScimToken(Base):
    """One provisioning token per workspace. Only its hash is stored."""
    __tablename__ = "scim_tokens"

    id         = Column(Integer, primary_key=True)
    org_id     = Column(Integer, ForeignKey("organizations.id"), unique=True, nullable=False)
    token_hash = Column(String(64), nullable=False, index=True)


class ScimDisabled(Base):
    """Accounts switched off by directory sync, so sync may switch only those back on."""
    __tablename__ = "scim_disabled"

    id      = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
