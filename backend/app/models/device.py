# models/device.py — Device profiles and biometric baselines.

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, ForeignKey
from app.database import Base


class DeviceProfile(Base):
    __tablename__ = "device_profiles"

    id           = Column(Integer, primary_key=True, index=True)
    user_id      = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    device_hash  = Column(String(64), nullable=False, index=True)
    os_name      = Column(String(50), default="Unknown")
    os_version   = Column(String(30), default="")
    browser_name = Column(String(50), default="Unknown")
    browser_ver  = Column(String(30), default="")
    device_type  = Column(String(20), default="desktop")
    trust_level  = Column(String(20), default="new")  # new | trusted | blocked
    first_seen   = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    last_seen    = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    login_count  = Column(Integer, default=1)


class BiometricBaselineRecord(Base):
    __tablename__ = "biometric_baselines"

    id               = Column(Integer, primary_key=True, index=True)
    user_id          = Column(Integer, ForeignKey("users.id"), nullable=False, unique=True, index=True)
    avg_dwell        = Column(Float, default=85.0)
    std_dwell        = Column(Float, default=25.0)
    avg_flight       = Column(Float, default=120.0)
    std_flight       = Column(Float, default=40.0)
    avg_mouse_speed  = Column(Float, default=0.5)
    std_mouse_speed  = Column(Float, default=0.2)
    avg_click_interval = Column(Float, default=1200.0)
    std_click_interval = Column(Float, default=500.0)
    sample_count     = Column(Integer, default=0)
    updated_at       = Column(DateTime, default=lambda: datetime.now(timezone.utc))
