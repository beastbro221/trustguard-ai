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
try:
    threading.Thread(target=refresh_feeds, kwargs={"force": True}, daemon=True).start()
except Exception:
    pass
