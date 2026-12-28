from fastapi import HTTPException

from app.config import settings

_COMMON = {"password", "password1", "password123", "passw0rd", "p@ssw0rd", "12345678", "123456789",
           "1234567890", "qwerty123", "qwertyuiop", "iloveyou", "welcome123", "admin123",
           "letmein123", "trustguard", "trustguard123", "passwordpassword", "123456789012345"}


def check_password(password: str, *personal: str) -> None:
    """Length and common-password rules (no character-mix rules, per NIST 800-63B-4)."""
    low = password.lower()
    if len(password) < settings.PASSWORD_MIN_LENGTH:
        raise HTTPException(400, f"Password must be at least {settings.PASSWORD_MIN_LENGTH} characters. A short sentence works well.")
    if low in _COMMON or len(set(low)) < 4 or any(p and len(p) > 3 and p.lower() in low for p in personal):
        raise HTTPException(400, "That password is too easy to guess.")
