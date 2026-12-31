"""Security summary for a period: what happened, and who needs attention."""
import csv
import io
from collections import Counter
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.risk_event import RiskEvent
from app.models.user import AuditLog, User, UserRole
from app.routes.mvp import _visible_user_ids
from app.utils.security import require_role

router = APIRouter(prefix="/summary", tags=["Reports"])
_lead = Depends(require_role(UserRole.admin, UserRole.analyst))

EVENTS = {"LOGIN": "Sign-in attempts scored", "LOGIN_FAILED": "Wrong passwords",
          "SESSION_BLOCKED": "Sign-ins blocked", "MFA_TRIGGERED": "Second step required",
          "SESSION_ENDED": "Sessions ended by staff", "ROLE_CHANGED": "Role changes"}


def build(db, actor, days: int) -> dict:
    ids = _visible_user_ids(db, actor)
    since = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=days)
    logs = db.query(AuditLog.event_type, AuditLog.user_id).filter(
        AuditLog.user_id.in_(ids), AuditLog.created_at >= since).all()
    risks = db.query(RiskEvent.risk_type, RiskEvent.severity, RiskEvent.user_id).filter(
        RiskEvent.user_id.in_(ids), RiskEvent.timestamp >= since).all()
    counts = Counter(event for event, _ in logs)
    serious = Counter(uid for _, severity, uid in risks if severity in ("high", "critical"))
    blocked = Counter(uid for event, uid in logs if event == "SESSION_BLOCKED")
    attention = (serious + blocked).most_common(10)
    names = dict(db.query(User.id, User.username).filter(User.id.in_([u for u, _ in attention])).all())
    return {
        "days": days,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "people": len(set(ids)),
        "totals": [{"label": label, "count": counts.get(key, 0)} for key, label in EVENTS.items()],
        "risks": [{"label": kind.replace("_", " "), "count": n}
                  for kind, n in Counter(kind for kind, _, _ in risks).most_common()],
        "attention": [{"username": names.get(uid, "unknown"), "count": n} for uid, n in attention],
    }


@router.get("")
def summary(days: int = Query(30, ge=1, le=365), db: Session = Depends(get_db), actor: User = _lead):
    return build(db, actor, days)


@router.get("/export.csv")
def export(days: int = Query(30, ge=1, le=365), db: Session = Depends(get_db), actor: User = _lead):
    data = build(db, actor, days)
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["section", "item", "count"])
    for section in ("totals", "risks", "attention"):
        for row in data[section]:
            item = row.get("label") or row["username"]
            if item.startswith(("=", "+", "-", "@")):
                item = "'" + item                     # stop spreadsheet formulas
            writer.writerow([section, item, row["count"]])
    return Response(out.getvalue(), media_type="text/csv")
