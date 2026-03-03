# services/risk_engine.py — Stateless trust-score math and risk-level mapping.
# Keeping this in a service layer makes it trivial to unit test.

from app.config import settings


# ── Risk bands ────────────────────────────────────────────────────────────────
_BANDS = [
    (75, "Low"),       # Green  — full access
    (50, "Medium"),    # Amber  — limited access, monitor closely
    (30, "High"),      # Red    — restricted access, step-up auth
    (0,  "Critical"),  # Dark   — session terminated
]


def get_risk_level(score: float) -> str:
    for threshold, label in _BANDS:
        if score >= threshold:
            return label
    return "Critical"


def apply_penalty(score: float, penalty: int) -> float:
    """Apply a penalty and floor at 0."""
    return max(0.0, score - penalty)


def is_terminated(score: float) -> bool:
    return score < settings.SESSION_KILL_THRESHOLD


def build_assessment(score: float, anomaly_detected: bool = False, anomaly_score: float = 0.0) -> dict:
    """
    Assemble the full trust assessment payload sent to the frontend.

    Args:
        score:            Current trust score 0–100.
        anomaly_detected: Whether Isolation Forest flagged this event.
        anomaly_score:    Raw anomaly magnitude (higher = more anomalous).
    """
    risk = get_risk_level(score)
    return {
        "trust_score":       round(score, 1),
        "risk_level":        risk,
        "session_terminated": is_terminated(score),
        "anomaly_detected":  anomaly_detected,
        "anomaly_score":     anomaly_score,
        "access_policy":     _access_policy(risk),
    }


def _access_policy(risk_level: str) -> str:
    policies = {
        "Low":      "Full access granted",
        "Medium":   "Access granted — monitoring active",
        "High":     "Restricted access — step-up auth required",
        "Critical": "Access denied — session terminated",
    }
    return policies.get(risk_level, "Unknown")