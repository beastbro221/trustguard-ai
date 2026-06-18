# services/anomaly_model.py — Multi-feature Isolation Forest anomaly detector.
#
# Features used for detection (matching real-world Zero Trust signals):
#   1. login_hour      — 0-23 (UTC). Off-hours → suspicious.
#   2. failed_attempts — Count of recent failed logins before success.
#   3. ip_changed      — 0 or 1. Mid-session IP change is a major red flag.
#   4. request_rate    — Simulated requests-per-minute (activity spike).
#
# Training: synthetic "normal" business-hours sessions with some noise.
# In production: retrain per-user on their historical behaviour.

import numpy as np
from sklearn.ensemble import IsolationForest
from dataclasses import dataclass

np.random.seed(42)

# ── Training data generation ──────────────────────────────────────────────────
_n = 1000

# Normal logins: clustered 08:00-18:00
_hours          = np.random.normal(13, 3, _n).clip(7, 19)
# Normal: zero or one failed attempt
_failed         = np.random.choice([0, 0, 0, 1, 1, 2], size=_n)
# Normal: no IP change
_ip_changed     = np.zeros(_n)
# Normal request rate: 5-30 req/min
_request_rate   = np.random.normal(15, 5, _n).clip(1, 35)

_X_train = np.column_stack([_hours, _failed, _ip_changed, _request_rate])

# ── Model ─────────────────────────────────────────────────────────────────────
_model = IsolationForest(
    n_estimators=200,
    contamination=0.05,   # expect 5 % of training as anomalous
    max_samples="auto",
    random_state=42,
)
_model.fit(_X_train)


# ── Input dataclass ───────────────────────────────────────────────────────────

@dataclass
class LoginContext:
    """All contextual signals gathered at login / reassessment time."""
    login_hour:     int   # 0-23
    failed_attempts: int  # failed logins in last hour
    ip_changed:     int   # 0 = same IP, 1 = different IP
    request_rate:   float # approximate requests per minute


# ── Public API ────────────────────────────────────────────────────────────────

def score_anomaly(ctx: LoginContext) -> tuple[bool, float]:
    """
    Run the context through the Isolation Forest.

    Returns:
        (is_anomalous, anomaly_score)
        anomaly_score: lower (more negative) = more anomalous.
                       score_samples() returns negative; we negate for readability.
    """
    X = np.array([[ctx.login_hour, ctx.failed_attempts, ctx.ip_changed, ctx.request_rate]])
    prediction    = _model.predict(X)[0]          # +1 normal, -1 anomaly
    anomaly_score = float(-_model.score_samples(X)[0])  # higher = more anomalous

    return (prediction == -1), round(anomaly_score, 4)


def is_anomalous_login(login_hour: int) -> bool:
    """
    Convenience wrapper used by auth.py.

    Checks whether the given login hour alone looks anomalous,
    using neutral defaults for the other context features.

    Args:
        login_hour: UTC hour of the login attempt (0-23).

    Returns:
        True if the Isolation Forest flags the session as anomalous.
    """
    ctx = LoginContext(
        login_hour=login_hour,
        failed_attempts=0,
        ip_changed=0,
        request_rate=15.0,
    )
    is_anomalous, _ = score_anomaly(ctx)
    return is_anomalous