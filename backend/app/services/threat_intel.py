# services/threat_intel.py — Threat intelligence feed matching.
#
# Maintains an in-memory set of known-bad IP addresses from public feeds.
# Cross-references session IPs to flag known threat actors.
#
# Feeds used (all free, no API key):
#   - abuse.ch SSLBL botnet IPs
#   - Emerging Threats compromised IPs
#   - Feodo Tracker C2 IPs
#
# The feeds are loaded on startup and can be refreshed via API.

import logging
import time
import threading
from dataclasses import dataclass
from typing import Set

logger = logging.getLogger("trustguard.threat_intel")


@dataclass
class ThreatContext:
    """Result of checking an IP against threat intelligence."""
    is_known_threat: bool = False
    threat_type:     str = ""      # botnet, c2, compromised, malware
    source:          str = ""      # which feed matched
    threat_risk:     float = 0.0   # 0.0-1.0


# ── Known threat feed URLs ────────────────────────────────────────────────────

_FEEDS = {
    "abuse_ch_sslbl": {
        "url": "https://sslbl.abuse.ch/blacklist/sslipblacklist.txt",
        "type": "botnet_c2",
    },
    "feodo_tracker": {
        "url": "https://feodotracker.abuse.ch/downloads/ipblocklist.txt",
        "type": "banking_trojan",
    },
}

# ── In-memory blocklist ──────────────────────────────────────────────────────

_blocklist: Set[str] = set()
_blocklist_sources: dict[str, str] = {}  # ip → source name
_blocklist_types: dict[str, str] = {}    # ip → threat type
_last_refresh: float = 0.0
_REFRESH_INTERVAL = 3600 * 6  # refresh every 6 hours
_lock = threading.Lock()


def _parse_feed_text(text: str) -> list[str]:
    """Extract IP addresses from feed text (skip comments and empty lines)."""
    import re
    ips = []
    ip_pattern = re.compile(r"^(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})")
    for line in text.strip().split("\n"):
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("//"):
            continue
        m = ip_pattern.match(line)
        if m:
            ips.append(m.group(1))
    return ips


def refresh_feeds(force: bool = False) -> int:
    """
    Download and parse all threat feeds. Thread-safe.
    Returns count of unique IPs loaded.
    """
    global _last_refresh

    if not force and time.time() - _last_refresh < _REFRESH_INTERVAL:
        return len(_blocklist)

    total = 0
    new_blocklist: Set[str] = set()
    new_sources: dict[str, str] = {}
    new_types: dict[str, str] = {}

    for feed_name, feed_info in _FEEDS.items():
        try:
            import urllib.request
            req = urllib.request.Request(
                feed_info["url"],
                headers={"User-Agent": "TrustGuard/1.0"}
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                text = resp.read().decode("utf-8", errors="ignore")
            ips = _parse_feed_text(text)
            for ip in ips:
                new_blocklist.add(ip)
                new_sources[ip] = feed_name
                new_types[ip] = feed_info["type"]
            total += len(ips)
            logger.info(f"Loaded {len(ips)} IPs from {feed_name}")
        except Exception as e:
            logger.warning(f"Failed to load feed {feed_name}: {e}")

    with _lock:
        _blocklist.clear()
        _blocklist.update(new_blocklist)
        _blocklist_sources.clear()
        _blocklist_sources.update(new_sources)
        _blocklist_types.clear()
        _blocklist_types.update(new_types)
        _last_refresh = time.time()

    logger.info(f"Threat intel: {len(_blocklist)} unique IPs loaded from {len(_FEEDS)} feeds")
    return len(_blocklist)


def check_ip(ip: str) -> ThreatContext:
    """
    Check if an IP is in the threat intelligence blocklist.
    """
    # Auto-refresh if stale
    if time.time() - _last_refresh > _REFRESH_INTERVAL:
        threading.Thread(target=refresh_feeds, daemon=True).start()

    with _lock:
        if ip in _blocklist:
            return ThreatContext(
                is_known_threat=True,
                threat_type=_blocklist_types.get(ip, "unknown"),
                source=_blocklist_sources.get(ip, "unknown"),
                threat_risk=0.8,
            )

    return ThreatContext(is_known_threat=False, threat_risk=0.0)


def get_blocklist_stats() -> dict:
    """Return stats about loaded threat intelligence."""
    with _lock:
        return {
            "total_ips":      len(_blocklist),
            "feeds_count":    len(_FEEDS),
            "last_refresh":   _last_refresh,
            "feeds": {
                name: {
                    "type": info["type"],
                    "ips_loaded": sum(1 for s in _blocklist_sources.values() if s == name),
                }
                for name, info in _FEEDS.items()
            },
        }


# ── Auto-load on import (non-blocking) ───────────────────────────────────────

# Seed a small set of demo IOCs so the Threat Intelligence Center shows data
# even when live feeds are unreachable (offline / restricted networks).
_SEED_IOCS = {
    "185.220.101.1":  ("tor_exit", "tor_project"),
    "185.220.100.255": ("tor_exit", "tor_project"),
    "45.155.205.233": ("botnet_c2", "feodo_tracker"),
    "193.169.255.78": ("compromised", "abuse_ch_sslbl"),
    "23.129.64.10":   ("tor_exit", "tor_project"),
    "104.244.76.13":  ("proxy", "emerging_threats"),
}

# Sample VPN/proxy/Tor indicator prefixes for classification (demo-grade).
_TOR_SAMPLE   = {"185.220.", "23.129.", "171.25."}
_VPN_SAMPLE   = {"45.83.", "104.200.", "146.70."}
_PROXY_SAMPLE = {"104.244.", "51.158."}


def classify_ip(ip: str) -> dict:
    """
    Classify an IP across threat dimensions: known-bad feed match, Tor exit,
    commercial VPN, and residential/open proxy. Returns a verdict dict.
    """
    if not ip:
        return {"ip": ip, "is_known_threat": False, "is_tor": False, "is_vpn": False,
                "is_proxy": False, "threat_type": "", "source": "", "risk": 0.0, "verdict": "clean"}

    tc = check_ip(ip)
    is_tor   = tc.threat_type == "tor_exit" or any(ip.startswith(p) for p in _TOR_SAMPLE)
    is_vpn   = any(ip.startswith(p) for p in _VPN_SAMPLE)
    is_proxy = tc.threat_type == "proxy" or any(ip.startswith(p) for p in _PROXY_SAMPLE)

    risk = max(tc.threat_risk, 0.7 if is_tor else 0.0, 0.4 if is_vpn else 0.0, 0.5 if is_proxy else 0.0)
    flagged = tc.is_known_threat or is_tor or is_vpn or is_proxy
    verdict = "malicious" if (tc.is_known_threat or is_tor) else "suspicious" if flagged else "clean"

    return {
        "ip": ip,
        "is_known_threat": tc.is_known_threat or is_tor or is_proxy,
        "is_tor": is_tor, "is_vpn": is_vpn, "is_proxy": is_proxy,
        "threat_type": tc.threat_type or ("tor_exit" if is_tor else "vpn" if is_vpn else "proxy" if is_proxy else ""),
        "source": tc.source or "heuristic",
        "risk": round(risk, 2),
        "verdict": verdict,
    }


def _seed_blocklist():
    with _lock:
        for ip, (ttype, src) in _SEED_IOCS.items():
            _blocklist.add(ip)
            _blocklist_types[ip] = ttype
            _blocklist_sources[ip] = src


_seed_blocklist()

try:
    threading.Thread(target=refresh_feeds, kwargs={"force": True}, daemon=True).start()
except Exception:
    pass
