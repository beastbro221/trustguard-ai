# services/mvp_trust.py — MVP trust scoring + adaptive response.
#
# Implements the brutally-focused MVP model that answers:
#   "Is the currently logged-in user still the legitimate user?"
#
# Trust score = 100 - penalties:
#   new_device     -> -25
#   new_country    -> -35
#   anomaly        -> -20
#   unusual_time   -> -10
#
# Adaptive response (on the final clamped score):
#   score  > 75      -> allow
#   50 <= score <= 75 -> mfa   (require step-up MFA)
#   score  < 50      -> terminate

from dataclasses import dataclass

# Penalty weights — the single source of truth for the MVP.
PENALTY_NEW_DEVICE   = 25
PENALTY_NEW_COUNTRY  = 35
PENALTY_ANOMALY      = 20
PENALTY_UNUSUAL_TIME = 10


@dataclass
class TrustFactors:
    new_device:   bool = False
    new_country:  bool = False
    anomaly:      bool = False
    unusual_time: bool = False


def risk_level(score: int) -> str:
    """MVP risk bands: Low (>75), Medium (50-75), High (<50)."""
    if score > 75:
        return "Low"
    if score >= 50:
        return "Medium"
    return "High"


def decide(score: int) -> str:
    """Adaptive response decision for a score."""
    if score > 75:
        return "allow"
    if score >= 50:
        return "mfa"
    return "terminate"


def compute_trust(factors: TrustFactors) -> dict:
    """
    Compute the MVP trust assessment.

    Returns a JSON-serialisable dict with the score, risk level, the adaptive
    decision, the boolean factors and an itemised breakdown of penalties.
    """
    breakdown = []
    score = 100

    if factors.new_device:
        score -= PENALTY_NEW_DEVICE
        breakdown.append({"factor": "New Device", "penalty": -PENALTY_NEW_DEVICE})
    if factors.new_country:
        score -= PENALTY_NEW_COUNTRY
        breakdown.append({"factor": "New Country", "penalty": -PENALTY_NEW_COUNTRY})
    if factors.anomaly:
        score -= PENALTY_ANOMALY
        breakdown.append({"factor": "Anomalous Behavior", "penalty": -PENALTY_ANOMALY})
    if factors.unusual_time:
        score -= PENALTY_UNUSUAL_TIME
        breakdown.append({"factor": "Unusual Login Time", "penalty": -PENALTY_UNUSUAL_TIME})

    score = max(0, min(100, score))
    decision = decide(score)

    return {
        "trust_score":        score,
        "risk_level":         risk_level(score),
        "decision":           decision,                 # allow | mfa | terminate
        "mfa_required":       decision == "mfa",
        "session_terminated": decision == "terminate",
        "anomaly_detected":   factors.anomaly,
        "factors": {
            "new_device":   factors.new_device,
            "new_country":  factors.new_country,
            "anomaly":      factors.anomaly,
            "unusual_time": factors.unusual_time,
        },
        "breakdown": breakdown,
    }
