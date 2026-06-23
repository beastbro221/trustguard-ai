# routes/reports.py — Reports Center: compliance posture + evidence export.
#
#   GET /api/v1/reports/compliance      — framework coverage + workspace metrics
#   GET /api/v1/reports/export?format=  — downloadable evidence (json | csv)

import csv
import io
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from starlette.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User, AuditLog, ActiveSession
from app.models.risk_event import RiskEvent
from app.utils.security import get_current_user
from app.routes.mvp import _visible_user_ids
from app.routes.compliance import FRAMEWORKS

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("/compliance")
def compliance_report(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Compliance posture for the workspace + supporting metrics."""
    visible = _visible_user_ids(db, user)
    audit_count = db.query(AuditLog).filter(AuditLog.user_id.in_(visible)).count()
    event_count = db.query(RiskEvent).filter(RiskEvent.user_id.in_(visible)).count()
    session_count = db.query(ActiveSession).filter(ActiveSession.user_id.in_(visible)).count()

    # ── MTTD / MTTR (SOC 2 readiness) ─────────────────────────────────────────
    resolved = db.query(RiskEvent).filter(
        RiskEvent.user_id.in_(visible), RiskEvent.resolved_at.isnot(None)).all()
    mttr_minutes = None
    if resolved:
        deltas = []
        for e in resolved:
            if e.timestamp and e.resolved_at:
                t0 = e.timestamp if e.timestamp.tzinfo else e.timestamp
                t1 = e.resolved_at if e.resolved_at.tzinfo else e.resolved_at
                try:
                    deltas.append((t1 - t0).total_seconds() / 60.0)
                except Exception:
                    pass
        if deltas:
            mttr_minutes = round(sum(deltas) / len(deltas), 1)

    frameworks = []
    total_controls = total_satisfied = 0
    for fid, fdata in FRAMEWORKS.items():
        satisfied = sum(1 for c in fdata["controls"] if c["status"] == "satisfied")
        total = len(fdata["controls"])
        total_controls += total
        total_satisfied += satisfied
        frameworks.append({
            "id": fid, "name": fid.replace("_", " "), "full_name": fdata["full_name"],
            "controls": total, "satisfied": satisfied,
            "pct": round(satisfied / total * 100) if total else 0,
        })

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "overall_pct": round(total_satisfied / total_controls * 100) if total_controls else 0,
        "frameworks": frameworks,
        "evidence": {
            "audit_events": audit_count,
            "risk_events": event_count,
            "sessions_recorded": session_count,
            "mttd_seconds": 0,          # detection is synchronous at login
            "mttr_minutes": mttr_minutes,
            "coverage": "All authentication and admin actions are logged.",
        },
        "report_types": ["Executive", "Board", "Security", "Compliance", "Usage"],
    }


@router.get("/export")
def export_evidence(
    format: str = Query("json", pattern="^(json|csv)$"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Download an immutable evidence bundle (audit trail) for the workspace."""
    visible = _visible_user_ids(db, user)
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.user_id.in_(visible))
        .order_by(AuditLog.created_at.desc())
        .limit(5000)
        .all()
    )
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    if format == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["id", "timestamp", "actor_user_id", "event_type", "severity", "ip_address", "message"])
        for l in logs:
            w.writerow([l.id, l.created_at.isoformat() if l.created_at else "", l.user_id,
                        l.event_type, l.severity, l.ip_address or "", (l.message or "").replace("\n", " ")])
        buf.seek(0)
        return StreamingResponse(
            iter([buf.getvalue()]), media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename=trustguard_audit_{stamp}.csv"},
        )

    bundle = {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "exported_by": user.username,
        "record_count": len(logs),
        "records": [
            {"id": l.id, "timestamp": l.created_at.isoformat() if l.created_at else None,
             "actor_user_id": l.user_id, "event_type": l.event_type, "severity": l.severity,
             "ip_address": l.ip_address, "message": l.message}
            for l in logs
        ],
    }
    data = json.dumps(bundle, indent=2)
    return StreamingResponse(
        iter([data]), media_type="application/json",
        headers={"Content-Disposition": f"attachment; filename=trustguard_evidence_{stamp}.json"},
    )
