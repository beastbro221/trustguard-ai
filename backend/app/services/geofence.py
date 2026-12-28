"""Is this person allowed to work from where they are?"""
import json
import math
from datetime import datetime, timezone

from app.models.geofence import Geofence, GeofenceAssignment, GeofenceRequest
from app.models.risk_event import RiskEvent


def _metres(lat, lon, origin_lat, origin_lon):
    """Flat-earth projection, accurate enough for a campus-sized area."""
    x = (lon - origin_lon) * 111_320 * math.cos(math.radians(origin_lat))
    y = (lat - origin_lat) * 110_540
    return x, y


def inside(points, lat, lon, slack_m=0.0) -> bool:
    ring = [_metres(a, b, lat, lon) for a, b in points]   # the person is at (0, 0)
    hit = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        if (y1 > 0) != (y2 > 0) and 0 < (x2 - x1) * (-y1) / (y2 - y1) + x1:
            hit = not hit
        dx, dy = x2 - x1, y2 - y1
        t = max(0.0, min(1.0, -(x1 * dx + y1 * dy) / ((dx * dx + dy * dy) or 1)))
        if math.hypot(x1 + t * dx, y1 + t * dy) <= slack_m:
            return True
    return hit


def fences_for(db, user_id):
    return db.query(Geofence).join(GeofenceAssignment, GeofenceAssignment.fence_id == Geofence.id
                                   ).filter(GeofenceAssignment.user_id == user_id).all()


def has_approval(db, user_id) -> bool:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    return db.query(GeofenceRequest).filter(
        GeofenceRequest.user_id == user_id, GeofenceRequest.status == "approved",
        GeofenceRequest.approved_until > now,
    ).first() is not None


def allowed_here(db, user_id, location) -> bool:
    """location is None or has latitude, longitude, accuracy."""
    fences = fences_for(db, user_id)
    if not fences or has_approval(db, user_id):
        return True
    if location is None:
        return False
    # GPS is imprecise: allow up to 100 m over the line.
    slack = min(max(location.accuracy, 0), 100)
    return any(inside(json.loads(f.points), location.latitude, location.longitude, slack) for f in fences)


def raise_request(db, user_id, location) -> None:
    """Open one pending request for the analyst (no duplicates)."""
    pending = db.query(GeofenceRequest).filter(
        GeofenceRequest.user_id == user_id, GeofenceRequest.status == "pending").first()
    if not pending:
        pending = GeofenceRequest(user_id=user_id)
        db.add(pending)
        db.add(RiskEvent(user_id=user_id, risk_type="geofence", severity="high",
                         message="Outside the assigned work boundary" if location else "Location not shared"))
    if location:
        pending.latitude, pending.longitude = location.latitude, location.longitude
