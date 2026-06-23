# routes/threat.py — Threat Intelligence Center.
#
#   GET  /api/v1/threat-intel/stats   — feed + blocklist stats
#   GET  /api/v1/threat-intel/iocs    — sample of known indicators
#   POST /api/v1/threat-intel/check   — classify an IP (known-bad / Tor / VPN / proxy)

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.services import threat_intel
from app.utils.security import get_current_user

router = APIRouter(prefix="/threat-intel", tags=["Threat Intelligence"])


class CheckRequest(BaseModel):
    ip: str


@router.get("/stats")
def stats(user=Depends(get_current_user)):
    s = threat_intel.get_blocklist_stats()
    last = s.get("last_refresh") or 0
    s["last_refresh_iso"] = (
        datetime.fromtimestamp(last, tz=timezone.utc).isoformat() if last else None
    )
    return s


@router.get("/iocs")
def iocs(user=Depends(get_current_user)):
    """Return a sample of known indicators of compromise."""
    with threat_intel._lock:
        sample = list(threat_intel._blocklist)[:50]
        return [
            {
                "ip": ip,
                "type": threat_intel._blocklist_types.get(ip, "unknown"),
                "source": threat_intel._blocklist_sources.get(ip, "unknown"),
            }
            for ip in sample
        ]


@router.post("/check")
def check(body: CheckRequest, user=Depends(get_current_user)):
    """Classify an IP across known-bad, Tor, VPN, and proxy dimensions."""
    return threat_intel.classify_ip(body.ip.strip())
