# services/behavioral.py — MVP behavioral signal collection.
#
# Captures the contextual signals the MVP trust model needs at each login:
#   - login hour (UTC 0-23)
#   - device  (browser + OS parsed from the User-Agent)
#   - country (derived from the request IP)
#   - new-device / new-country detection (vs. the user's session history)
#   - unusual-time detection
#
# Kept dependency-free: simple User-Agent string matching and a lightweight
# IP-to-country heuristic. A real deployment would swap in a GeoIP database.

import ipaddress
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.models.user import ActiveSession


# ── Device parsing ────────────────────────────────────────────────────────────

def parse_device(user_agent: Optional[str]) -> str:
    """Return a human label like 'Chrome on Windows' from a User-Agent string."""
    ua = (user_agent or "").lower()

    # Browser
    if "edg" in ua:
        browser = "Edge"
    elif "opr" in ua or "opera" in ua:
        browser = "Opera"
    elif "chrome" in ua and "chromium" not in ua:
        browser = "Chrome"
    elif "firefox" in ua:
        browser = "Firefox"
    elif "safari" in ua:
        browser = "Safari"
    else:
        browser = "Unknown Browser"

    # OS
    # iPhones also say "like Mac OS X", so check them before macOS.
    if "windows" in ua:
        os_name = "Windows"
    elif "iphone" in ua or "ipad" in ua:
        os_name = "iOS"
    elif "android" in ua:
        os_name = "Android"
    elif "mac os" in ua or "macintosh" in ua:
        os_name = "macOS"
    elif "linux" in ua:
        os_name = "Linux"
    else:
        os_name = "Unknown OS"

    return f"{browser} on {os_name}"


# ── Country derivation ────────────────────────────────────────────────────────

def derive_country(ip: Optional[str], header_country: Optional[str] = None) -> str:
    """
    Derive country from the request.

    Prefers an explicit geo header (e.g. set by a CDN/proxy such as
    CF-IPCountry). Falls back to a coarse heuristic for private/loopback
    addresses, otherwise 'Unknown'.
    """
    if header_country:
        return header_country.strip().upper()

    if not ip:
        return "Unknown"

    # Local / private addresses are treated as the local dev country.
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return "Unknown"
    if address.is_private or address.is_loopback:
        return "Local"

    return "Unknown"


# ── Time heuristic ────────────────────────────────────────────────────────────

def is_unusual_time(hour_utc: int) -> bool:
    """A login between 00:00 and 06:00 UTC is treated as an unusual time."""
    return 0 <= hour_utc < 6


# ── History lookups ───────────────────────────────────────────────────────────

def _trusted_sessions(db: Session, user_id: int):
    """Return a query for sessions that count as 'established trust' for this user.

    Only sessions with trust_score > 75 (Low risk, fully allowed) are used as the
    baseline.  Blocked or medium-risk sessions don't vouch for a device or country.
    """
    return db.query(ActiveSession).filter(
        ActiveSession.user_id == user_id,
        ActiveSession.trust_score > 75,
    )


def is_new_device(db: Session, user_id: int, device: str) -> bool:
    """
    True if this device has not appeared in any trusted (score > 75) session.

    First-login exception: if the user has NO trusted sessions at all, every
    attribute is treated as known — they have no baseline to compare against,
    so we don't penalise them on their very first login.
    """
    trusted = _trusted_sessions(db, user_id)
    if trusted.first() is None:
        return False   # first login — no baseline; don't penalise
    return trusted.filter(ActiveSession.device == device).first() is None


def is_new_country(db: Session, user_id: int, country: str) -> bool:
    """True if this country has not appeared in any trusted session (ignoring Unknown)."""
    if country == "Unknown":
        return False
    trusted = _trusted_sessions(db, user_id)
    if trusted.first() is None:
        return False   # first login — no baseline
    return trusted.filter(ActiveSession.country == country).first() is None


def client_ip(request) -> Optional[str]:
    """Best-effort client IP, honoring X-Forwarded-For from a proxy."""
    xff = request.headers.get("x-forwarded-for")
    if xff:
        return xff.split(",")[0].strip()
    return request.client.host if request.client else None