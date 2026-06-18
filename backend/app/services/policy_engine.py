# services/policy_engine.py — PBAC / ABAC Zero Trust policy controller.
#
# Evaluates access decisions based on dynamic context:
#   - Trust score & risk level
#   - Device posture (trusted/new/headless)
#   - Geo context (location, impossible travel)
#   - Biometric match
#   - Threat intelligence
#   - Resource sensitivity
#
# Actions: ALLOW, STEP_UP_MFA, RESTRICT, DENY

import logging
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger("trustguard.policy")


# ── Action constants ──────────────────────────────────────────────────────────

ALLOW        = "ALLOW"
STEP_UP_MFA  = "STEP_UP_MFA"
RESTRICT     = "RESTRICT"
DENY         = "DENY"


@dataclass
class PolicyContext:
    """All signals available for policy evaluation."""
    trust_score:         int   = 85
    risk_level:          str   = "Low"
    device_trusted:      bool  = True
    is_new_device:       bool  = False
    is_headless:         bool  = False
    biometric_match:     bool  = True
    biometric_risk:      float = 0.0
    geo_risk:            float = 0.0
    is_impossible_travel: bool = False
    is_known_threat:     bool  = False
    threat_type:         str   = ""
    failed_attempts:     int   = 0
    resource_sensitivity: str  = "normal"  # normal | sensitive | critical
    user_role:           str   = "user"
    ip_address:          str   = ""


@dataclass
class PolicyDecision:
    """Result of policy evaluation."""
    action:       str = ALLOW
    reason:       str = ""
    conditions:   list = field(default_factory=list)
    risk_factors: list = field(default_factory=list)


# ── Default policy rules ──────────────────────────────────────────────────────

_DEFAULT_POLICIES = [
    # Priority order: first match wins (highest priority first)

    {
        "name": "threat_intel_block",
        "priority": 100,
        "condition": lambda ctx: ctx.is_known_threat,
        "action": DENY,
        "reason": "IP matched known threat intelligence feed",
    },
    {
        "name": "impossible_travel_block",
        "priority": 95,
        "condition": lambda ctx: ctx.is_impossible_travel and ctx.trust_score < 60,
        "action": DENY,
        "reason": "Impossible travel detected with low trust score",
    },
    {
        "name": "headless_browser_block",
        "priority": 90,
        "condition": lambda ctx: ctx.is_headless,
        "action": DENY,
        "reason": "Headless browser detected — potential automated attack",
    },
    {
        "name": "critical_risk_deny",
        "priority": 85,
        "condition": lambda ctx: ctx.risk_level == "Critical",
        "action": DENY,
        "reason": "Trust score in Critical range — session terminated",
    },
    {
        "name": "high_risk_critical_resource",
        "priority": 80,
        "condition": lambda ctx: ctx.risk_level == "High" and ctx.resource_sensitivity == "critical",
        "action": DENY,
        "reason": "High risk user accessing critical resource",
    },
    {
        "name": "brute_force_block",
        "priority": 75,
        "condition": lambda ctx: ctx.failed_attempts >= 5,
        "action": DENY,
        "reason": "Too many failed authentication attempts",
    },
    {
        "name": "high_risk_mfa",
        "priority": 60,
        "condition": lambda ctx: ctx.risk_level == "High",
        "action": STEP_UP_MFA,
        "reason": "High risk — step-up authentication required",
    },
    {
        "name": "medium_risk_sensitive_mfa",
        "priority": 55,
        "condition": lambda ctx: ctx.risk_level == "Medium" and ctx.resource_sensitivity in ("sensitive", "critical"),
        "action": STEP_UP_MFA,
        "reason": "Medium risk accessing sensitive resource — MFA required",
    },
    {
        "name": "new_device_mfa",
        "priority": 50,
        "condition": lambda ctx: ctx.is_new_device and not ctx.device_trusted,
        "action": STEP_UP_MFA,
        "reason": "Login from unrecognized device — verification required",
    },
    {
        "name": "impossible_travel_mfa",
        "priority": 45,
        "condition": lambda ctx: ctx.is_impossible_travel,
        "action": STEP_UP_MFA,
        "reason": "Impossible travel detected — additional verification required",
    },
    {
        "name": "biometric_mismatch_restrict",
        "priority": 40,
        "condition": lambda ctx: ctx.biometric_risk > 0.6,
        "action": RESTRICT,
        "reason": "Behavioral biometrics mismatch — limited access",
    },
    {
        "name": "medium_risk_restrict",
        "priority": 30,
        "condition": lambda ctx: ctx.risk_level == "Medium",
        "action": RESTRICT,
        "reason": "Medium risk — monitoring active, some actions restricted",
    },
]


# ── Evaluation ────────────────────────────────────────────────────────────────

def evaluate_policy(ctx: PolicyContext) -> PolicyDecision:
    """
    Evaluate all policies against the current context.
    Returns the highest-priority matching decision.
    """
    # Sort by priority (highest first)
    policies = sorted(_DEFAULT_POLICIES, key=lambda p: p["priority"], reverse=True)

    matched_factors = []
    decision = PolicyDecision(action=ALLOW, reason="All checks passed — full access granted")

    for policy in policies:
        try:
            if policy["condition"](ctx):
                matched_factors.append({
                    "policy":   policy["name"],
                    "action":   policy["action"],
                    "reason":   policy["reason"],
                    "priority": policy["priority"],
                })
                # First match sets the action (highest priority)
                if not decision.conditions:
                    decision.action = policy["action"]
                    decision.reason = policy["reason"]
                decision.conditions.append(policy["name"])
        except Exception as e:
            logger.warning(f"Policy {policy['name']} evaluation error: {e}")

    decision.risk_factors = matched_factors
    return decision


def get_access_policies() -> list[dict]:
    """Return all configured policies (for admin UI display)."""
    return [
        {
            "name":     p["name"],
            "priority": p["priority"],
            "action":   p["action"],
            "reason":   p["reason"],
        }
        for p in sorted(_DEFAULT_POLICIES, key=lambda p: p["priority"], reverse=True)
    ]
