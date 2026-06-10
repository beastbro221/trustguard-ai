# services/risk_engine.py — Trust score math and risk-level mapping.

from app.config import settings

_BANDS = [
    (75, "Low"),
    (50, "Medium"),
    (30, "High"),
    (0,  "Critical"),
]


def calculate_risk_level(score: int) -> str:
    for threshold, label in _BANDS:
        if score >= threshold:
            return label
    return "Critical"


def apply_anomaly_penalty(score: int) -> int:
    return max(0, score - settings.ANOMALY_PENALTY)


def apply_suspicious_penalty(score: int) -> int:
    return max(0, score - settings.SUSPICIOUS_PENALTY)


def is_session_terminated(score: int) -> bool:
    return score < settings.SESSION_KILL_THRESHOLD


def build_trust_response(score: int, anomaly_detected: bool = False) -> dict:
    """Return the complete trust payload. All values are JSON-serialisable."""
    risk = calculate_risk_level(score)
    policies = {
        "Low":      "Full access granted",
        "Medium":   "Access granted — monitoring active",
        "High":     "Restricted — step-up auth required",
        "Critical": "Access denied — session terminated",
    }
    return {
        "trust_score":        int(score),          # always int — never float
        "risk_level":         risk,
        "session_terminated": is_session_terminated(score),
        "anomaly_detected":   anomaly_detected,
        "access_policy":      policies.get(risk, "Unknown"),
    }