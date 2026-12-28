from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text

from app.database import Base


def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Geofence(Base):
    """One premises boundary: a polygon stored as [[lat, lon], ...]."""
    __tablename__ = "geofences"

    id     = Column(Integer, primary_key=True)
    org_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    name   = Column(String(80), nullable=False)
    points = Column(Text, nullable=False)


class GeofenceAssignment(Base):
    __tablename__ = "geofence_assignments"

    id       = Column(Integer, primary_key=True)
    fence_id = Column(Integer, ForeignKey("geofences.id"), nullable=False, index=True)
    user_id  = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)


class GeofenceRequest(Base):
    """Created when someone is outside their boundary; an analyst decides."""
    __tablename__ = "geofence_requests"

    id             = Column(Integer, primary_key=True)
    user_id        = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    status         = Column(String(10), default="pending", nullable=False)
    latitude       = Column(Float, nullable=True)
    longitude      = Column(Float, nullable=True)
    created_at     = Column(DateTime, default=_now)
    decided_by     = Column(Integer, ForeignKey("users.id"), nullable=True)
    approved_until = Column(DateTime, nullable=True)     # UTC
