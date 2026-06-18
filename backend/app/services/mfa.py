# services/mfa.py — TOTP-based Multi-Factor Authentication.
#
# Uses pyotp for TOTP generation and verification.
# Step-up MFA is triggered automatically when trust score falls into Medium range (40-74).

import hashlib
import hmac
import time
import struct
import base64
import logging
from typing import Optional

logger = logging.getLogger("trustguard.mfa")

# ── TOTP implementation (no pyotp dependency needed) ─────────────────────────

def _generate_secret(length: int = 20) -> str:
    """Generate a random base32-encoded secret."""
    import os
    raw = os.urandom(length)
    return base64.b32encode(raw).decode("ascii").rstrip("=")


def _hotp(secret_b32: str, counter: int, digits: int = 6) -> str:
    """Generate HOTP code per RFC 4226."""
    # Decode base32 secret (add padding if needed)
    padded = secret_b32 + "=" * (8 - len(secret_b32) % 8) if len(secret_b32) % 8 else secret_b32
    key = base64.b32decode(padded.upper())

    # Counter as 8-byte big-endian
    msg = struct.pack(">Q", counter)
    h = hmac.new(key, msg, hashlib.sha1).digest()

    # Dynamic truncation
    offset = h[-1] & 0x0F
    code = struct.unpack(">I", h[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(code % (10 ** digits)).zfill(digits)


def _totp(secret_b32: str, time_step: int = 30, digits: int = 6) -> str:
    """Generate current TOTP code."""
    counter = int(time.time()) // time_step
    return _hotp(secret_b32, counter, digits)


def _verify_totp(secret_b32: str, code: str, window: int = 1) -> bool:
    """Verify TOTP code with a ±window tolerance."""
    counter = int(time.time()) // 30
    for offset in range(-window, window + 1):
        if _hotp(secret_b32, counter + offset) == code:
            return True
    return False


# ── Public API ────────────────────────────────────────────────────────────────

def generate_enrollment() -> dict:
    """
    Generate a new MFA enrollment.
    Returns secret and provisioning URI for QR code generation.
    """
    secret = _generate_secret()
    uri = f"otpauth://totp/TrustGuard:{secret[:8]}?secret={secret}&issuer=TrustGuard%20AI&algorithm=SHA1&digits=6&period=30"

    return {
        "secret": secret,
        "provisioning_uri": uri,
        "qr_data": uri,
    }


def verify_code(secret: str, code: str) -> bool:
    """Verify a TOTP code against a secret."""
    if not code or not secret:
        return False
    return _verify_totp(secret, code.strip())


def get_current_code(secret: str) -> str:
    """Get the current TOTP code (for testing/debug only)."""
    return _totp(secret)


def should_require_mfa(trust_score: int, risk_level: str) -> bool:
    """
    Determine if step-up MFA should be triggered.
    MFA required for Medium risk (40-74) and High risk (30-49).
    """
    return risk_level in ("Medium", "High") and trust_score < 75
