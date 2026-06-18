# services/device_fingerprint.py — Device posture & fingerprinting.
#
# Generates a stable device identity hash from browser/OS attributes.
# Tracks "known devices" per user for trust scoring.

import hashlib
import re
from dataclasses import dataclass
from typing import Optional


@dataclass
class DeviceAttributes:
    """Attributes collected by the frontend DeviceFingerprint class."""
    user_agent:       str = ""
    screen_width:     int = 0
    screen_height:    int = 0
    color_depth:      int = 0
    timezone_offset:  int = 0     # minutes from UTC
    language:         str = ""
    platform:         str = ""
    hardware_concurrency: int = 0
    canvas_hash:      str = ""    # hash of canvas fingerprint
    webgl_renderer:   str = ""
    webgl_vendor:     str = ""
    touch_support:    bool = False


@dataclass
class ParsedDevice:
    """Structured device info extracted from raw attributes."""
    os_name:       str = "Unknown"
    os_version:    str = ""
    browser_name:  str = "Unknown"
    browser_version: str = ""
    device_type:   str = "desktop"  # desktop | mobile | tablet
    device_hash:   str = ""
    is_headless:   bool = False


# ── User-Agent parsing ────────────────────────────────────────────────────────

_OS_PATTERNS = [
    (r"Windows NT 10\.0", "Windows", "10/11"),
    (r"Windows NT 6\.3",  "Windows", "8.1"),
    (r"Windows NT 6\.1",  "Windows", "7"),
    (r"Mac OS X ([\d_]+)", "macOS", None),
    (r"Android ([\d.]+)",  "Android", None),
    (r"iPhone OS ([\d_]+)", "iOS", None),
    (r"iPad.*OS ([\d_]+)",  "iPadOS", None),
    (r"Linux",              "Linux", ""),
    (r"CrOS",               "ChromeOS", ""),
]

_BROWSER_PATTERNS = [
    (r"Edg/([\d.]+)",     "Edge"),
    (r"OPR/([\d.]+)",     "Opera"),
    (r"Chrome/([\d.]+)",  "Chrome"),
    (r"Firefox/([\d.]+)", "Firefox"),
    (r"Safari/([\d.]+)",  "Safari"),
]


def _parse_user_agent(ua: str) -> tuple:
    """Extract OS and browser from User-Agent string."""
    os_name, os_ver = "Unknown", ""
    for pattern, name, fixed_ver in _OS_PATTERNS:
        m = re.search(pattern, ua)
        if m:
            os_name = name
            if fixed_ver is not None:
                os_ver = fixed_ver
            elif m.groups():
                os_ver = m.group(1).replace("_", ".")
            break

    browser_name, browser_ver = "Unknown", ""
    for pattern, name in _BROWSER_PATTERNS:
        m = re.search(pattern, ua)
        if m:
            browser_name = name
            browser_ver = m.group(1)
            break

    return os_name, os_ver, browser_name, browser_ver


def _detect_device_type(ua: str, touch: bool) -> str:
    """Classify as desktop, mobile, or tablet."""
    ua_lower = ua.lower()
    if "ipad" in ua_lower or "tablet" in ua_lower:
        return "tablet"
    if any(x in ua_lower for x in ["iphone", "android", "mobile"]):
        return "mobile"
    return "desktop"


def _detect_headless(ua: str, attrs: DeviceAttributes) -> bool:
    """Check for headless browser indicators (Puppeteer, Playwright, etc.)."""
    ua_lower = ua.lower()
    headless_signals = [
        "headless" in ua_lower,
        attrs.webgl_renderer == "" and attrs.canvas_hash == "",
        attrs.screen_width == 0 and attrs.screen_height == 0,
        "phantomjs" in ua_lower,
    ]
    return sum(headless_signals) >= 2


# ── Public API ────────────────────────────────────────────────────────────────

def generate_device_hash(attrs: DeviceAttributes) -> str:
    """
    Generate a stable fingerprint hash from device attributes.
    This hash stays the same across sessions on the same browser/device.
    """
    components = [
        attrs.user_agent,
        f"{attrs.screen_width}x{attrs.screen_height}",
        str(attrs.color_depth),
        str(attrs.timezone_offset),
        attrs.language,
        attrs.platform,
        str(attrs.hardware_concurrency),
        attrs.canvas_hash,
        attrs.webgl_renderer,
        attrs.webgl_vendor,
    ]
    raw = "|".join(components)
    return hashlib.sha256(raw.encode()).hexdigest()[:32]


def parse_device(attrs: DeviceAttributes) -> ParsedDevice:
    """
    Parse raw device attributes into structured device info.
    """
    os_name, os_ver, browser_name, browser_ver = _parse_user_agent(attrs.user_agent)
    device_type = _detect_device_type(attrs.user_agent, attrs.touch_support)
    is_headless = _detect_headless(attrs.user_agent, attrs)
    device_hash = generate_device_hash(attrs)

    return ParsedDevice(
        os_name=os_name,
        os_version=os_ver,
        browser_name=browser_name,
        browser_version=browser_ver,
        device_type=device_type,
        device_hash=device_hash,
        is_headless=is_headless,
    )


def compute_device_risk(parsed: ParsedDevice, known_hashes: list[str]) -> dict:
    """
    Score device risk.

    Returns:
        {
            "device_trusted": bool,
            "device_risk": 0.0-1.0,
            "is_headless": bool,
            "is_new_device": bool,
            "device_hash": str,
            "device_info": { os, browser, type }
        }
    """
    is_new = parsed.device_hash not in known_hashes
    risk = 0.0

    if is_new:
        risk += 0.3
    if parsed.is_headless:
        risk += 0.5
    if parsed.os_name == "Unknown":
        risk += 0.1
    if parsed.browser_name == "Unknown":
        risk += 0.1

    return {
        "device_trusted":  not is_new and not parsed.is_headless,
        "device_risk":     round(min(risk, 1.0), 4),
        "is_headless":     parsed.is_headless,
        "is_new_device":   is_new,
        "device_hash":     parsed.device_hash,
        "device_info": {
            "os":      f"{parsed.os_name} {parsed.os_version}".strip(),
            "browser": f"{parsed.browser_name} {parsed.browser_version}".strip(),
            "type":    parsed.device_type,
        },
    }
