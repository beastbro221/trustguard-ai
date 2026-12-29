"""Attendance, breaks, time-off requests and timesheet export."""
import csv
import io
from datetime import date, datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import AuditLog, User, UserRole
from app.models.work import Shift, WorkRequest
from app.routes.mvp import _visible_user_ids
from app.utils.security import get_current_user, require_role

router = APIRouter(prefix="/work", tags=["Attendance"])
_lead = Depends(require_role(UserRole.admin, UserRole.analyst))


class ClockIn(BaseModel):
    action: Literal["in", "break", "resume", "out"]


class RequestIn(BaseModel):
    kind: Literal["leave", "correction"]
    day_from: date
    day_to: date
    note: str = Field(min_length=3, max_length=300)


class Decision(BaseModel):
    approve: bool


def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _minutes(s: Shift) -> int:
    end = s.ended_at or s.break_started or _now()
    return max(0, int((end - s.started_at).total_seconds() - s.break_seconds) // 60)


def _row(s: Shift, name: str) -> dict:
    state = "finished" if s.ended_at else "on break" if s.break_started else "working"
    return {"username": name, "started_at": s.started_at.isoformat() + "Z",
            "ended_at": s.ended_at.isoformat() + "Z" if s.ended_at else None,
            "worked_minutes": _minutes(s), "state": state}


def _shifts(db, ids):
    since = _now() - timedelta(days=31)
    return (db.query(Shift, User.username).join(User, User.id == Shift.user_id)
            .filter(Shift.user_id.in_(ids), Shift.started_at >= since)
            .order_by(Shift.started_at.desc()).all())


@router.post("/clock")
def clock(body: ClockIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    shift = db.query(Shift).filter(Shift.user_id == user.id, Shift.ended_at.is_(None)).first()
    now = _now()
    on_break = bool(shift and shift.break_started)
    allowed = {"in": shift is None, "break": bool(shift) and not on_break,
               "resume": on_break, "out": bool(shift)}
    if not allowed[body.action]:
        raise HTTPException(409, "That action does not match your current shift.")
    if body.action == "in":
        db.add(Shift(user_id=user.id, started_at=now, break_seconds=0))
    elif body.action == "break":
        shift.break_started = now
    else:
        if shift.break_started:
            shift.break_seconds += int((now - shift.break_started).total_seconds())
            shift.break_started = None
        if body.action == "out":
            shift.ended_at = now
    db.commit()
    return {"message": "Saved"}


@router.get("/me")
def mine(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return [_row(s, n) for s, n in _shifts(db, [user.id])]


@router.get("/team")
def team(db: Session = Depends(get_db), actor: User = _lead):
    return [_row(s, n) for s, n in _shifts(db, _visible_user_ids(db, actor))]


@router.get("/timesheet.csv")
def timesheet(db: Session = Depends(get_db), actor: User = _lead):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["employee", "started (UTC)", "ended (UTC)", "worked minutes"])
    for s, name in _shifts(db, _visible_user_ids(db, actor)):
        safe = "'" + name if name.startswith(("=", "+", "-", "@")) else name   # spreadsheet formulas
        writer.writerow([safe, s.started_at, s.ended_at or "", _minutes(s)])
    return Response(out.getvalue(), media_type="text/csv")


@router.post("/requests", status_code=201)
def ask(body: RequestIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if body.day_to < body.day_from:
        raise HTTPException(400, "The end date is before the start date.")
    db.add(WorkRequest(user_id=user.id, kind=body.kind, day_from=body.day_from.isoformat(),
                       day_to=body.day_to.isoformat(), note=body.note))
    db.commit()
    return {"message": "Sent for approval"}


@router.get("/requests")
def requests(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = (db.query(WorkRequest, User.username).join(User, User.id == WorkRequest.user_id)
            .filter(WorkRequest.user_id.in_(_visible_user_ids(db, user)))
            .order_by(WorkRequest.id.desc()).limit(100))
    return [{"id": r.id, "username": n, "mine": r.user_id == user.id, "kind": r.kind,
             "day_from": r.day_from, "day_to": r.day_to, "note": r.note, "status": r.status}
            for r, n in rows]


@router.post("/requests/{request_id}")
def decide(request_id: int, body: Decision, db: Session = Depends(get_db), actor: User = _lead):
    row = db.get(WorkRequest, request_id)
    if not row or row.user_id not in _visible_user_ids(db, actor):
        raise HTTPException(404, "Request not found")
    if row.user_id == actor.id:
        raise HTTPException(403, "You cannot approve your own request.")
    if row.status != "pending":
        raise HTTPException(409, "Already decided")
    row.status = "approved" if body.approve else "denied"
    row.decided_by = actor.id
    db.add(AuditLog(user_id=row.user_id, event_type="WORK_REQUEST", severity="info",
                    message=f"{actor.username} {row.status} a {row.kind} request"))
    db.commit()
    return {"message": row.status}
