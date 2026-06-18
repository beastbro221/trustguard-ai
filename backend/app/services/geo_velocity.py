# services/geo_velocity.py — IP geolocation & impossible-travel detection.
#
# Uses ip-api.com (free, no key, 45 req/min) for geolocation.
# Calculates haversine distance between login locations.
# Flags "impossible travel" when distance/time ratio exceeds physical limits.

import math
import time
import logging
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger("trustguard.geo")

# In-memory cache to avoid hammering the free API
_geo_cache: dict[str, dict] = {}
_CACHE_TTL = 3600  # 1 hour


@dataclass
class GeoLocation:
    """Geolocation result for an IP address."""
    ip:          str = ""
    country:     str = "Unknown"
    country_code: str = ""
    region:      str = ""
    city:        str = ""
    lat:         float = 0.0
    lng:         float = 0.0
    isp:         str = ""
    is_vpn:      bool = False
    is_proxy:    bool = False
    is_tor:      bool = False


@dataclass
class GeoContext:
    """Full geo-velocity analysis result."""
    location:            GeoLocation
    distance_km:         float = 0.0
    time_since_last_h:   float = 0.0
    speed_kmh:           float = 0.0
    is_impossible_travel: bool = False
    geo_risk:            float = 0.0


# ── High-risk countries (example list for demo — customize per deployment) ────
_HIGH_RISK_COUNTRIES = {"KP", "IR", "SY", "RU", "CN"}


# ── Haversine formula ─────────────────────────────────────────────────────────

def _haversine(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Calculate great-circle distance between two points in km."""
    R = 6371.0  # Earth radius in km
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = (math.sin(dlat / 2) ** 2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
         math.sin(dlng / 2) ** 2)
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


# ── IP Geolocation ────────────────────────────────────────────────────────────

def geolocate_ip(ip: str) -> GeoLocation:
    """
    Look up IP geolocation using ip-api.com.
    Falls back to unknown if the API is unavailable.
    """
    # Skip private / localhost IPs
    if ip in ("127.0.0.1", "::1", "localhost") or ip.startswith("192.168.") or ip.startswith("10."):
        return GeoLocation(ip=ip, country="Local", city="Localhost", lat=0, lng=0)

    # Check cache
    cached = _geo_cache.get(ip)
    if cached and time.time() - cached["_ts"] < _CACHE_TTL:
        return cached["geo"]

    try:
        import urllib.request
        import json

        url = f"http://ip-api.com/json/{ip}?fields=status,country,countryCode,regionName,city,lat,lon,isp,proxy,hosting"
        req = urllib.request.Request(url, headers={"User-Agent": "TrustGuard/1.0"})
        with urllib.request.urlopen(req, timeout=3) as resp:
            data = json.loads(resp.read().decode())

        if data.get("status") == "success":
            geo = GeoLocation(
                ip=ip,
                country=data.get("country", "Unknown"),
                country_code=data.get("countryCode", ""),
                region=data.get("regionName", ""),
                city=data.get("city", ""),
                lat=data.get("lat", 0.0),
                lng=data.get("lon", 0.0),
                isp=data.get("isp", ""),
                is_proxy=data.get("proxy", False),
            )
            _geo_cache[ip] = {"geo": geo, "_ts": time.time()}
            return geo
    except Exception as e:
        logger.warning(f"Geo lookup failed for {ip}: {e}")

    return GeoLocation(ip=ip)


# ── Impossible Travel Detection ───────────────────────────────────────────────

def check_geo_velocity(
    current_ip:    str,
    last_lat:      Optional[float] = None,
    last_lng:      Optional[float] = None,
    last_login_ts: Optional[float] = None,  # Unix timestamp
) -> GeoContext:
    """
    Perform full geo-velocity analysis.

    Impossible travel: >500 km in < 1 hour → physically impossible.
    """
    geo = geolocate_ip(current_ip)

    # No previous location → first login
    if last_lat is None or last_lng is None or last_login_ts is None:
        risk = 0.0
        if geo.country_code in _HIGH_RISK_COUNTRIES:
            risk += 0.3
        if geo.is_proxy or geo.is_vpn or geo.is_tor:
            risk += 0.2
        return GeoContext(location=geo, geo_risk=round(risk, 4))

    # Calculate distance and speed
    distance = _haversine(last_lat, last_lng, geo.lat, geo.lng)
    elapsed_h = max((time.time() - last_login_ts) / 3600.0, 0.001)
    speed = distance / elapsed_h

    # Impossible travel: > 900 km/h (faster than commercial jets)
    is_impossible = distance > 500 and speed > 900

    # Risk scoring
    risk = 0.0
    if is_impossible:
        risk += 0.5
    if distance > 2000:
        risk += 0.1
    if geo.country_code in _HIGH_RISK_COUNTRIES:
        risk += 0.3
    if geo.is_proxy or geo.is_vpn:
        risk += 0.15
    if geo.is_tor:
        risk += 0.3

    return GeoContext(
        location=geo,
        distance_km=round(distance, 1),
        time_since_last_h=round(elapsed_h, 2),
        speed_kmh=round(speed, 1),
        is_impossible_travel=is_impossible,
        geo_risk=round(min(risk, 1.0), 4),
    )
