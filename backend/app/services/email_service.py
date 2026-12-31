# services/email_service.py — Transactional email via Resend.
#
# Sends: email verification, org invites, password resets.
# Falls back to logging in development when RESEND_API_KEY is empty.

import logging
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt

from app.config import settings

logger = logging.getLogger("trustguard.email")


# ── JWT helpers for email tokens ──────────────────────────────────────────────

def _create_email_token(data: dict, expires_hours: int = 24) -> str:
    """Create a time-expiring JWT for email links."""
    payload = data.copy()
    payload["exp"] = datetime.now(timezone.utc) + timedelta(hours=expires_hours)
    payload["jti"] = secrets.token_hex(16)
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_email_token(token: str) -> dict:
    """Decode an email token. Raises jwt.InvalidTokenError on failure."""
    return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])


# ── Email senders ─────────────────────────────────────────────────────────────

def _send_email(to: str, subject: str, html: str) -> bool:
    """
    Send an email via Resend. Returns True on success.
    Falls back to logging in development mode.
    """
    if not settings.RESEND_API_KEY:
        if not settings.DEBUG:
            logger.error("Email not sent: RESEND_API_KEY is not set")
            return False
        # Local development only: show the link so you can click it.
        link = re.search(r'href="([^"]+)"', html)
        logger.warning("[DEV EMAIL] %s | %s | %s", to, subject, link.group(1) if link else html[:300])
        return True

    try:
        import resend
        resend.api_key = settings.RESEND_API_KEY

        resend.Emails.send({
            "from": settings.EMAIL_FROM,
            "to": [to],
            "subject": subject,
            "html": html,
        })
        logger.info(f"Email sent to {to}: {subject}")
        return True
    except Exception as e:
        logger.error(f"Failed to send email to {to}: {e}")
        return False


def send_verification_email(to: str, username: str) -> Optional[str]:
    """
    Send an email verification link.
    Returns the verification token for storage in the User model.
    """
    token = _create_email_token({"sub": username, "type": "email_verify"}, expires_hours=48)
    verify_url = f"{settings.FRONTEND_URL}/verify-email?token={token}"

    html = f"""
    <div style="font-family: 'Inter', sans-serif; max-width: 600px; margin: 0 auto; background: #0a1628; color: #e8f4ff; padding: 40px; border-radius: 12px;">
        <div style="text-align: center; margin-bottom: 32px;">
            <h1 style="color: #00b4d8; margin: 0;">🛡️ TrustGuard AI</h1>
            <p style="color: #8ba5c5; margin-top: 8px;">Zero Trust Identity Fabric</p>
        </div>
        <h2 style="color: #e8f4ff;">Verify your email address</h2>
        <p>Hi <strong>{username}</strong>, welcome to TrustGuard AI!</p>
        <p>Click the button below to verify your email address and activate your account:</p>
        <div style="text-align: center; margin: 32px 0;">
            <a href="{verify_url}" style="background: linear-gradient(135deg, #00b4d8, #00e5a0); color: #0a1628; text-decoration: none; padding: 14px 32px; border-radius: 8px; font-weight: 700; font-size: 16px;">
                Verify Email →
            </a>
        </div>
        <p style="color: #8ba5c5; font-size: 14px;">This link expires in 48 hours. If you didn't create an account, you can safely ignore this email.</p>
    </div>
    """

    success = _send_email(to, "Verify your email — TrustGuard AI", html)
    return token if success else None


def send_invite_email(to: str, org_id: int, org_name: str, inviter_name: str, role: str) -> Optional[str]:
    """
    Send an organization invite with a time-expiring JWT link.
    Returns the invite token.
    """
    token = _create_email_token({
        "type": "org_invite",
        "email": to,
        "org_id": org_id,
        "org_name": org_name,
        "role": role,
    }, expires_hours=72)

    invite_url = f"{settings.FRONTEND_URL}/accept-invite?token={token}"

    html = f"""
    <div style="font-family: 'Inter', sans-serif; max-width: 600px; margin: 0 auto; background: #0a1628; color: #e8f4ff; padding: 40px; border-radius: 12px;">
        <div style="text-align: center; margin-bottom: 32px;">
            <h1 style="color: #00b4d8; margin: 0;">🛡️ TrustGuard AI</h1>
        </div>
        <h2 style="color: #e8f4ff;">You've been invited!</h2>
        <p><strong>{inviter_name}</strong> has invited you to join <strong>{org_name}</strong> as a <strong>{role}</strong>.</p>
        <div style="text-align: center; margin: 32px 0;">
            <a href="{invite_url}" style="background: linear-gradient(135deg, #00b4d8, #00e5a0); color: #0a1628; text-decoration: none; padding: 14px 32px; border-radius: 8px; font-weight: 700; font-size: 16px;">
                Accept Invitation →
            </a>
        </div>
        <p style="color: #8ba5c5; font-size: 14px;">This invitation expires in 72 hours.</p>
    </div>
    """

    success = _send_email(to, f"You're invited to join {org_name} on TrustGuard AI", html)
    return token if success else None


def send_password_reset_email(to: str, username: str) -> Optional[str]:
    """Send a password reset link. Returns the reset token."""
    token = _create_email_token({"sub": username, "type": "password_reset"}, expires_hours=1)
    reset_url = f"{settings.FRONTEND_URL}/reset-password?token={token}"

    html = f"""
    <div style="font-family: 'Inter', sans-serif; max-width: 600px; margin: 0 auto; background: #0a1628; color: #e8f4ff; padding: 40px; border-radius: 12px;">
        <div style="text-align: center; margin-bottom: 32px;">
            <h1 style="color: #00b4d8; margin: 0;">🛡️ TrustGuard AI</h1>
        </div>
        <h2 style="color: #e8f4ff;">Reset your password</h2>
        <p>Hi <strong>{username}</strong>, we received a password reset request for your account.</p>
        <div style="text-align: center; margin: 32px 0;">
            <a href="{reset_url}" style="background: linear-gradient(135deg, #ff6b35, #ff2d55); color: white; text-decoration: none; padding: 14px 32px; border-radius: 8px; font-weight: 700; font-size: 16px;">
                Reset Password →
            </a>
        </div>
        <p style="color: #8ba5c5; font-size: 14px;">This link expires in 1 hour. If you didn't request this, you can safely ignore this email.</p>
    </div>
    """

    success = _send_email(to, "Reset your password — TrustGuard AI", html)
    return token if success else None


def send_email_otp(to: str, code: str) -> bool:
    """Send a one-time login code (Email OTP MFA)."""
    html = f"""
    <div style="font-family: 'Inter', sans-serif; max-width: 600px; margin: 0 auto; background: #0a1628; color: #e8f4ff; padding: 40px; border-radius: 12px;">
        <div style="text-align: center; margin-bottom: 24px;">
            <h1 style="color: #00b4d8; margin: 0;">🛡️ TrustGuard AI</h1>
        </div>
        <h2 style="color: #e8f4ff;">Your verification code</h2>
        <p>Use this one-time code to complete sign-in. It expires in 10 minutes.</p>
        <div style="text-align: center; margin: 28px 0;">
            <span style="font-size: 34px; letter-spacing: 10px; font-weight: 800; color: #00e5a0;">{code}</span>
        </div>
        <p style="color: #8ba5c5; font-size: 14px;">If you didn't try to sign in, change your password immediately.</p>
    </div>
    """
    return _send_email(to, "Your TrustGuard verification code", html)
