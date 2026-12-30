# models/mfa.py — MFA enrollment model.

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Text
from app.database import Base
from app.utils.encrypted import EncryptedString


class MFAEnrollment(Base):
    __tablename__ = "mfa_enrollments"

    id          = Column(Integer, primary_key=True, index=True)
    user_id     = Column(Integer, ForeignKey("users.id"), nullable=False, unique=True, index=True)
    totp_secret = Column(EncryptedString, nullable=False)
    is_verified = Column(Boolean, default=False)
    enrolled_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    last_used   = Column(DateTime, nullable=True)


class MFABackupCode(Base):
    """
    Single-use recovery codes (Phase 1).
    Stored as salted SHA-256 hashes — plaintext is shown to the user only once.
    """
    __tablename__ = "mfa_backup_codes"

    id         = Column(Integer, primary_key=True, index=True)
    user_id    = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    code_hash  = Column(String(128), nullable=False)
    is_used    = Column(Boolean, default=False)
    used_at    = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class WebAuthnCredential(Base):
    """
    FIDO2 / WebAuthn credential (Phase 1 — phishing-resistant MFA).
    Supports YubiKeys, Apple Touch ID / Face ID, Windows Hello, etc.
    """
    __tablename__ = "webauthn_credentials"

    id              = Column(Integer, primary_key=True, index=True)
    user_id         = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    credential_id   = Column(String(512), nullable=False, unique=True, index=True)  # base64url
    public_key      = Column(Text, nullable=False)        # base64url COSE public key
    sign_count      = Column(Integer, default=0)
    device_label    = Column(String(120), default="Security Key")
    transports      = Column(String(120), nullable=True)  # usb,nfc,ble,internal
    aaguid          = Column(String(64), nullable=True)
    created_at      = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    last_used       = Column(DateTime, nullable=True)


class WebAuthnChallenge(Base):
    """Transient challenge store for WebAuthn registration/authentication ceremonies."""
    __tablename__ = "webauthn_challenges"

    id         = Column(Integer, primary_key=True, index=True)
    user_id    = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    challenge  = Column(String(256), nullable=False)
    purpose    = Column(String(20), default="register")  # register | authenticate
    expires_at = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
