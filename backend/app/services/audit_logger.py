# services/audit_logger.py — Structured security event logging.
# All significant security events are stored in the audit_logs table.
# This provides the immutable trail required for SOC investigations and compliance.

import json
from typing import Optional
from sqlalchemy.orm import Session

from app.models.user import AuditLog


class EventType:
    """Enumerated event type constants — use these instead of raw strings."""
    LOGIN_SUCCESS      = "LOGIN_SUCCESS"
    LOGIN_FAILED       = "LOGIN_FAILED"
    LOGOUT             = "LOGOUT"
    SESSION_CREATED    = "SESSION_CREATED"
    SESSION_TERMINATED = "SESSION_TERMINATED"
    ANOMALY_DETECTED   = "ANOMALY_DETECTED"
    SUSPICIOUS_ACTIVITY = "SUSPICIOUS_ACTIVITY"
    IP_CHANGED         = "IP_CHANGED"
    SCORE_UPDATED      = "SCORE_UPDATED"
    ADMIN_FORCE_LOGOUT = "ADMIN_FORCE_LOGOUT"
    ACCESS_DENIED      = "ACCESS_DENIED"
    RISK_THRESHOLD     = "RISK_THRESHOLD"


def log_event(
    db: Session,
    event_type: str,
    message: str,
    severity: str = "info",        # info | warning | critical
    user_id: Optional[int] = None,
    ip_address: Optional[str] = None,
    extra: Optional[dict] = None,  # arbitrary metadata serialised to JSON
) -> AuditLog:
    """
    Write a security event to the audit_logs table.

    Args:
        db:         Active DB session.
        event_type: One of EventType.* constants.
        message:    Human-readable event description.
        severity:   "info", "warning", or "critical".
        user_id:    FK to users.id — optional for pre-auth events.
        ip_address: Client IP address.
        extra:      Extra context (dict → stored as JSON string).

    Returns:
        The persisted AuditLog ORM object.
    """
    entry = AuditLog(
        user_id    = user_id,
        event_type = event_type,
        severity   = severity,
        message    = message,
        ip_address = ip_address,
        event_metadata = json.dumps(extra) if extra else None,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry