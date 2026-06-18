# services/biometrics.py — Behavioral biometrics analyzer.
#
# Analyzes keystroke cadence and mouse dynamics to differentiate
# real users from bots and detect session hijacking.
#
# Input: arrays of timing data from frontend JS collectors.
# Output: biometric_risk_score (0.0 = normal, 1.0 = anomalous)

import math
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class KeystrokeData:
    """Raw keystroke timing captured by the frontend."""
    dwell_times:  List[float] = field(default_factory=list)   # ms key held down
    flight_times: List[float] = field(default_factory=list)   # ms between key releases

@dataclass
class MouseData:
    """Raw mouse dynamics captured by the frontend."""
    speeds:       List[float] = field(default_factory=list)   # px/ms movement speed
    click_intervals: List[float] = field(default_factory=list)  # ms between clicks


@dataclass
class BiometricBaseline:
    """Per-user baseline built from historical sessions."""
    avg_dwell:       float = 85.0     # typical 70-120 ms
    std_dwell:       float = 25.0
    avg_flight:      float = 120.0    # typical 80-200 ms
    std_flight:      float = 40.0
    avg_mouse_speed: float = 0.5      # px/ms
    std_mouse_speed: float = 0.2
    avg_click_interval: float = 1200.0  # ms
    std_click_interval: float = 500.0
    sample_count:    int   = 0


def _z_score(value: float, mean: float, std: float) -> float:
    """Standard deviation distance from baseline."""
    if std < 1e-6:
        return 0.0
    return abs(value - mean) / std


def _mean(values: List[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _std(values: List[float]) -> float:
    if len(values) < 2:
        return 0.0
    m = _mean(values)
    return math.sqrt(sum((v - m) ** 2 for v in values) / (len(values) - 1))


def score_keystrokes(data: KeystrokeData, baseline: BiometricBaseline) -> float:
    """
    Score keystroke anomaly (0.0 = matches baseline, 1.0 = completely different).
    Uses z-score comparison against the user's historical baseline.
    """
    if not data.dwell_times and not data.flight_times:
        return 0.0  # no data → assume normal

    scores = []

    if data.dwell_times:
        avg_d = _mean(data.dwell_times)
        z = _z_score(avg_d, baseline.avg_dwell, baseline.std_dwell)
        scores.append(min(z / 3.0, 1.0))  # z=3 → score=1.0

        # Check for robotic consistency (too-perfect timing = bot)
        std_d = _std(data.dwell_times)
        if std_d < 5.0 and len(data.dwell_times) > 10:
            scores.append(0.8)  # suspiciously uniform typing

    if data.flight_times:
        avg_f = _mean(data.flight_times)
        z = _z_score(avg_f, baseline.avg_flight, baseline.std_flight)
        scores.append(min(z / 3.0, 1.0))

        std_f = _std(data.flight_times)
        if std_f < 5.0 and len(data.flight_times) > 10:
            scores.append(0.8)  # bot-like uniformity

    return _mean(scores) if scores else 0.0


def score_mouse(data: MouseData, baseline: BiometricBaseline) -> float:
    """
    Score mouse dynamics anomaly (0.0 = matches baseline, 1.0 = anomalous).
    """
    if not data.speeds and not data.click_intervals:
        return 0.0

    scores = []

    if data.speeds:
        avg_s = _mean(data.speeds)
        z = _z_score(avg_s, baseline.avg_mouse_speed, baseline.std_mouse_speed)
        scores.append(min(z / 3.0, 1.0))

        # Zero mouse movement for extended period = headless bot
        if all(s < 0.01 for s in data.speeds) and len(data.speeds) > 5:
            scores.append(0.9)

    if data.click_intervals:
        avg_c = _mean(data.click_intervals)
        z = _z_score(avg_c, baseline.avg_click_interval, baseline.std_click_interval)
        scores.append(min(z / 3.0, 1.0))

    return _mean(scores) if scores else 0.0


def compute_biometric_risk(
    keystroke: Optional[KeystrokeData] = None,
    mouse:    Optional[MouseData] = None,
    baseline: Optional[BiometricBaseline] = None,
) -> dict:
    """
    Compute combined biometric risk score.

    Returns:
        {
            "biometric_risk": 0.0-1.0,
            "keystroke_score": 0.0-1.0,
            "mouse_score": 0.0-1.0,
            "is_anomalous": bool,
            "indicators": ["robotic_typing", "no_mouse_movement", ...]
        }
    """
    bl = baseline or BiometricBaseline()
    ks = keystroke or KeystrokeData()
    ms = mouse or MouseData()

    k_score = score_keystrokes(ks, bl)
    m_score = score_mouse(ms, bl)

    # Weighted: keystrokes more reliable than mouse
    combined = k_score * 0.6 + m_score * 0.4 if (ks.dwell_times or ms.speeds) else 0.0

    indicators = []
    if k_score > 0.7:
        indicators.append("abnormal_typing_pattern")
    if ks.dwell_times and _std(ks.dwell_times) < 5.0 and len(ks.dwell_times) > 10:
        indicators.append("robotic_typing")
    if ms.speeds and all(s < 0.01 for s in ms.speeds):
        indicators.append("no_mouse_movement")
    if m_score > 0.7:
        indicators.append("abnormal_mouse_dynamics")

    return {
        "biometric_risk": round(combined, 4),
        "keystroke_score": round(k_score, 4),
        "mouse_score":     round(m_score, 4),
        "is_anomalous":    combined > 0.6,
        "indicators":      indicators,
    }


def update_baseline(baseline: BiometricBaseline, keystroke: KeystrokeData, mouse: MouseData) -> BiometricBaseline:
    """
    Incrementally update baseline with new session data (exponential moving average).
    """
    alpha = 0.1  # learning rate — slow adaptation
    n = baseline.sample_count

    if keystroke.dwell_times:
        new_avg = _mean(keystroke.dwell_times)
        new_std = _std(keystroke.dwell_times)
        if n > 0:
            baseline.avg_dwell = baseline.avg_dwell * (1 - alpha) + new_avg * alpha
            baseline.std_dwell = baseline.std_dwell * (1 - alpha) + new_std * alpha
        else:
            baseline.avg_dwell = new_avg
            baseline.std_dwell = new_std

    if keystroke.flight_times:
        new_avg = _mean(keystroke.flight_times)
        new_std = _std(keystroke.flight_times)
        if n > 0:
            baseline.avg_flight = baseline.avg_flight * (1 - alpha) + new_avg * alpha
            baseline.std_flight = baseline.std_flight * (1 - alpha) + new_std * alpha
        else:
            baseline.avg_flight = new_avg
            baseline.std_flight = new_std

    if mouse.speeds:
        new_avg = _mean(mouse.speeds)
        new_std = _std(mouse.speeds)
        if n > 0:
            baseline.avg_mouse_speed = baseline.avg_mouse_speed * (1 - alpha) + new_avg * alpha
            baseline.std_mouse_speed = baseline.std_mouse_speed * (1 - alpha) + new_std * alpha
        else:
            baseline.avg_mouse_speed = new_avg
            baseline.std_mouse_speed = new_std

    baseline.sample_count = n + 1
    return baseline
