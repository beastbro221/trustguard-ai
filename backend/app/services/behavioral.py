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

    Task 8: CF-IPCountry is only trusted when TRUST_CF_HEADER=true in config.
    When false (default), header_country is ignored, preventing country spoofing.
    Falls back to a private-IP heuristic, otherwise 'Unknown'.
    """
    from app.config import settings as _s
    if header_country and getattr(_s, "TRUST_CF_HEADER", False):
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

def _seen_before(db: Session, user_id: int, column, value) -> bool:
    """
    Return True if the value has been seen on a trusted session (score > 75),
    OR if the user has no trusted sessions at all (first login — no baseline).
    """
    q = db.query(ActiveSession).filter(
        ActiveSession.user_id == user_id,
        ActiveSession.trust_score > 75,
    )
    return q.first() is None or q.filter(column == value).first() is not None


def is_new_device(db: Session, user_id: int, device: str) -> bool:
    return not _seen_before(db, user_id, ActiveSession.device, device)


def is_new_country(db: Session, user_id: int, country: str) -> bool:
    return country != "Unknown" and not _seen_before(db, user_id, ActiveSession.country, country)


def client_ip(request) -> Optional[str]:
    """
    Return the real client IP.

    Task 8: X-Forwarded-For is NOT read here.  Instead, run uvicorn with
    --proxy-headers and --forwarded-allow-ips set to the proxy's network
    address (e.g. the Docker bridge subnet).  Uvicorn then rewrites
    request.client.host to the forwarded value only when the request
    arrives from a trusted proxy, so this function stays safe regardless.
    """
    return request.client.host if request.client else None