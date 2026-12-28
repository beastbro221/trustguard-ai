from datetime import datetime
from typing import Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.services import behavioral


def zone(name: Optional[str]) -> Optional[ZoneInfo]:
    try:
        return ZoneInfo(name) if name else None
    except (ZoneInfoNotFoundError, ValueError, OSError):
        return None


def is_unusual_login(schedule, now_utc: datetime, device_timezone: Optional[str]) -> bool:
    """
    With a schedule: unusual if the time in the assigned region is outside the
    allowed hours, or the device's clock is in a region with a different time.
    Without one: the default night rule, in the device's local time.
    """
    device = zone(device_timezone)
    assigned = zone(schedule.timezone) if schedule else None
    if not assigned:
        return behavioral.is_unusual_time(now_utc.astimezone(device).hour if device else now_utc.hour)

    local = now_utc.astimezone(assigned)
    if device and now_utc.astimezone(device).utcoffset() != local.utcoffset():
        return True
    now, start, end = local.strftime("%H:%M"), schedule.start_time, schedule.end_time
    inside = start <= now < end if start < end else (now >= start or now < end)  # night shifts
    return not inside
