# services/threat_detection.py — Identity threat detectors (Phase 3).
#
# Detects, in the live auth path:
#   - Brute force          : many failed attempts against ONE account from an IP
#   - Credential stuffing   : failed logins against MANY distinct accounts from one IP
#   - Password spraying      : one IP probing many usernames (few tries each)
#   - Impossible travel      : country change faster than physically possible
#   - Session hijacking      : concurrent active session from a different device
#
# Failed-login tracking is an in-memory sliding window (per-IP). Travel/hijack
# detection reads the user's recent ActiveSession rows.

import time
import threading
from collections import defaultdict, deque
from datetime import datetime, timezone

# ── Sliding-window failed-login tracker ───────────────────────────────────────

_WINDOW_SECONDS = 600          # 10-minute window
_lock = threading.Lock()
# ip -> deque[(ts, username)]
_failed: dict[str, deque] = defaultdict(deque)

# Thresholds
BRUTE_FORCE_PER_ACCOUNT = 5     # failures against the same account
STUFFING_DISTINCT_ACCTS = 5     # distinct accounts targeted from one IP
SPRAY_DISTINCT_ACCTS    = 8     # many accounts, low attempts each


def _prune(ip: str):
    cutoff = time.time() - _WINDOW_SECONDS
    dq = _failed[ip]
    while dq and dq[0][0] < cutoff:
        dq.popleft()


def record_failed_login(ip: str, username: str):
    if not ip:
        ip = "unknown"
    with _lock:
        _failed[ip].append((time.time(), (username or "").lower()))
        _prune(ip)


def analyze_failed_logins(ip: str, username: str) -> dict:
    """Return detected attack patterns for the current failed attempt."""
    if not ip:
        ip = "unknown"
    with _lock:
        _prune(ip)
        dq = list(_failed[ip])

    total = len(dq)
    distinct = {u for _, u in dq}
    per_account = sum(1 for _, u in dq if u == (username or "").lower())
    avg_per_acct = (total / len(distinct)) if distinct else 0

    findings = []
    if per_account >= BRUTE_FORCE_PER_ACCOUNT:
        findings.append({"type": "brute_force", "severity": "high",
                         "detail": f"{per_account} failed attempts on '{username}' from {ip}"})
    if len(distinct) >= STUFFING_DISTINCT_ACCTS and avg_per_acct <= 2.5:
        findings.append({"type": "password_spraying", "severity": "high",
                         "detail": f"{ip} probed {len(distinct)} accounts (low attempts each)"})
    elif len(distinct) >= STUFFING_DISTINCT_ACCTS:
        findings.append({"type": "credential_stuffing", "severity": "critical",
                         "detail": f"{ip} attempted {total} logins across {len(distinct)} accounts"})

    return {"ip": ip, "window_total": total, "distinct_accounts": len(distinct), "findings": findings}


def clear_ip(ip: str):
    """Reset tracking for an IP after a successful, clean login."""
    with _lock:
        _failed.pop(ip or "unknown", None)


# ── Impossible travel ─────────────────────────────────────────────────────────

def detect_impossible_travel(db, user_id: int, current_country: str) -> dict:
    """
    Heuristic impossible-travel: the user's most recent prior session was in a
    different country less than 2 hours ago. (Country-level; a production build
    would use lat/lng + haversine via geo_velocity.)
    """
    from app.models.user import ActiveSession

    if not current_country or current_country in ("Unknown", "Local"):
        return {"impossible": False}

    last = (db.query(ActiveSession)
            .filter(ActiveSession.user_id == user_id, ActiveSession.country.isnot(None))
            .order_by(ActiveSession.created_at.desc())
            .first())
    if not last or not last.country or last.country in ("Unknown", "Local"):
        return {"impossible": False}
    if last.country == current_country:
        return {"impossible": False}

    created = last.created_at
    if created and created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    elapsed_h = ((datetime.now(timezone.utc) - created).total_seconds() / 3600.0) if created else 999

    if elapsed_h < 2.0:
        return {"impossible": True, "from": last.country, "to": current_country,
                "elapsed_hours": round(elapsed_h, 2)}
    return {"impossible": False}


# ── Session hijacking ─────────────────────────────────────────────────────────

def detect_session_hijack(db, user_id: int, current_device: str) -> dict:
    """
    Flag a likely hijack: an ACTIVE session exists on a DIFFERENT device created
    within the last 30 minutes (concurrent use from two distinct devices).
    """
    from app.models.user import ActiveSession

    recent = (db.query(ActiveSession)
              .filter(ActiveSession.user_id == user_id, ActiveSession.is_active == True)
              .order_by(ActiveSession.created_at.desc())
              .limit(5)
              .all())
    now = datetime.now(timezone.utc)
    for s in recent:
        if s.device and current_device and s.device != current_device:
            created = s.created_at
            if created and created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)
            mins = ((now - created).total_seconds() / 60.0) if created else 999
            if mins < 30:
                return {"hijack": True, "other_device": s.device, "minutes_ago": round(mins, 1)}
    return {"hijack": False}
