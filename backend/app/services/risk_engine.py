# services/risk_engine.py — Enhanced weighted trust score engine.
#
# Trust score = 100 - sum(penalties)
#
# Penalty sources:
#   - Anomaly detection (Isolation Forest): -25
#   - Geo-velocity violation: -20
#   - Impossible travel: -30
#   - Unknown/new device: -10
#   - Headless browser: -40
#   - Threat intel match: -35
#   - Biometric mismatch: -15
#   - Failed attempts: -5 each (max -25)
#   - VPN/Proxy/Tor: -10
#   - Suspicious action: -15

from app.config import settings

_BANDS = [
    (75, "Low"),
    (50, "Medium"),
    (30, "High"),
    (0,  "Critical"),
]

# ── Penalty weights ───────────────────────────────────────────────────────────

PENALTIES = {
    "anomaly_detected":     25,
    "geo_velocity_risk":    20,
    "impossible_travel":    30,
    "new_device":           10,
    "headless_browser":     40,
    "threat_intel_match":   35,
    "biometric_mismatch":   15,
    "failed_attempt":       5,     # per attempt, max 5
    "vpn_proxy_tor":        10,
    "suspicious_action":    15,
}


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


def calculate_weighted_score(factors: dict) -> tuple[int, list]:
    """
    Calculate trust score using weighted penalties.

    Args:
        factors: dict of risk signals, e.g.:
            {
                "anomaly_detected": True,
                "is_impossible_travel": False,
                "is_new_device": True,
                "is_headless": False,
                "is_known_threat": False,
                "biometric_risk": 0.3,  # 0.0-1.0
                "geo_risk": 0.1,
                "failed_attempts": 2,
                "is_vpn": False,
            }

    Returns:
        (score, risk_factors_list)
    """
    score = 100
    risk_factors = []

    # Anomaly detection
    if factors.get("anomaly_detected"):
        penalty = PENALTIES["anomaly_detected"]
        score -= penalty
        risk_factors.append({"factor": "Anomaly Detected", "penalty": -penalty, "severity": "high"})

    # Impossible travel
    if factors.get("is_impossible_travel"):
        penalty = PENALTIES["impossible_travel"]
        score -= penalty
        risk_factors.append({"factor": "Impossible Travel", "penalty": -penalty, "severity": "critical"})
    elif factors.get("geo_risk", 0) > 0.2:
        penalty = int(PENALTIES["geo_velocity_risk"] * factors["geo_risk"])
        score -= penalty
        risk_factors.append({"factor": "Geo-Velocity Risk", "penalty": -penalty, "severity": "medium"})

    # Device trust
    if factors.get("is_headless"):
        penalty = PENALTIES["headless_browser"]
        score -= penalty
        risk_factors.append({"factor": "Headless Browser", "penalty": -penalty, "severity": "critical"})
    elif factors.get("is_new_device"):
        penalty = PENALTIES["new_device"]
        score -= penalty
        risk_factors.append({"factor": "New Device", "penalty": -penalty, "severity": "low"})

    # Threat intelligence
    if factors.get("is_known_threat"):
        penalty = PENALTIES["threat_intel_match"]
        score -= penalty
        risk_factors.append({"factor": "Threat Intel Match", "penalty": -penalty, "severity": "critical"})

    # Biometric mismatch
    bio_risk = factors.get("biometric_risk", 0)
    if bio_risk > 0.4:
        penalty = int(PENALTIES["biometric_mismatch"] * bio_risk)
        score -= penalty
        risk_factors.append({"factor": "Biometric Mismatch", "penalty": -penalty, "severity": "high"})

    # Failed attempts
    failed = min(factors.get("failed_attempts", 0), 5)
    if failed > 0:
        penalty = PENALTIES["failed_attempt"] * failed
        score -= penalty
        risk_factors.append({"factor": f"Failed Attempts ({failed})", "penalty": -penalty, "severity": "medium"})

    # VPN/Proxy/Tor
    if factors.get("is_vpn") or factors.get("is_proxy") or factors.get("is_tor"):
        penalty = PENALTIES["vpn_proxy_tor"]
        score -= penalty
        risk_factors.append({"factor": "VPN/Proxy/Tor Detected", "penalty": -penalty, "severity": "medium"})

    score = max(0, min(100, score))
    return score, risk_factors


def build_trust_response(score: int, anomaly_detected: bool = False, risk_factors: list = None) -> dict:
    """Return the complete trust payload. All values are JSON-serialisable."""
    risk = calculate_risk_level(score)
    policies = {
        "Low":      "Full access granted",
        "Medium":   "Access granted — monitoring active",
        "High":     "Restricted — step-up auth required",
        "Critical": "Access denied — session terminated",
    }
    return {
        "trust_score":        int(score),
        "risk_level":         risk,
        "session_terminated": is_session_terminated(score),
        "anomaly_detected":   anomaly_detected,
        "access_policy":      policies.get(risk, "Unknown"),
        "risk_factors":       risk_factors or [],
    }