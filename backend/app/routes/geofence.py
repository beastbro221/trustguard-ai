"""Geo-fencing: analysts draw boundaries, assign people and approve exceptions."""
import json
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.geofence import Geofence, GeofenceAssignment, GeofenceRequest
from app.models.organization import OrgMembership
from app.models.user import ActiveSession, AuditLog, User, UserRole
from app.routes.mvp import _visible_user_ids
from app.services.geofence import allowed_here, fences_for, raise_request
from app.utils.security import get_current_user, require_role

router = APIRouter(prefix="/geo", tags=["Geo-fencing"])
_soc = Depends(require_role(UserRole.admin, UserRole.analyst))


class Location(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    accuracy: float = Field(default=0, ge=0)


class FenceIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    points: List[Tuple[float, float]] = Field(min_length=3, max_length=200)


class AssignIn(BaseModel):
    fence_ids: List[int]


class DecisionIn(BaseModel):
    approve: bool
    hours: int = Field(default=8, ge=1, le=72)


class PingIn(BaseModel):
    location: Optional[Location] = None


def _org_ids(db, user) -> list:
    return [m.org_id for m in db.query(OrgMembership).filter(OrgMembership.user_id == user.id)]


def _target(db, actor, user_id) -> User:
    """A member of the actor's workspace; analysts cannot manage themselves."""
    if user_id not in _visible_user_ids(db, actor):
        raise HTTPException(404, "User not found in your workspace")
    if user_id == actor.id and actor.role != UserRole.admin:
        raise HTTPException(403, "Ask an admin to change your own access")
    return db.get(User, user_id)


def _log(db, user_id, event, message):
    db.add(AuditLog(user_id=user_id, event_type=event, severity="warning", message=message))


@router.get("/fences")
def list_fences(db: Session = Depends(get_db), actor: User = _soc):
    rows = db.query(Geofence).filter(Geofence.org_id.in_(_org_ids(db, actor))).order_by(Geofence.name)
    return [{"id": f.id, "name": f.name, "points": json.loads(f.points)} for f in rows]


@router.post("/fences", status_code=201)
def create_fence(body: FenceIn, db: Session = Depends(get_db), actor: User = _soc):
    orgs = _org_ids(db, actor)
    if not orgs:
        raise HTTPException(400, "You are not in a workspace")
    if any(not (-90 <= a <= 90 and -180 <= b <= 180) for a, b in body.points):
        raise HTTPException(400, "A point is outside the map")
    fence = Geofence(org_id=orgs[0], name=body.name, points=json.dumps(body.points))
    db.add(fence)
    _log(db, actor.id, "GEOFENCE_CREATED", f"{actor.username} drew boundary '{body.name}'")
    db.commit()
    return {"id": fence.id, "name": fence.name, "points": body.points}


@router.delete("/fences/{fence_id}")
def delete_fence(fence_id: int, db: Session = Depends(get_db), actor: User = _soc):
    fence = db.get(Geofence, fence_id)
    if not fence or fence.org_id not in _org_ids(db, actor):
        raise HTTPException(404, "Boundary not found")
    db.query(GeofenceAssignment).filter(GeofenceAssignment.fence_id == fence.id).delete()
    _log(db, actor.id, "GEOFENCE_DELETED", f"{actor.username} deleted boundary '{fence.name}'")
    db.delete(fence)
    db.commit()
    return {"message": "Deleted"}


@router.get("/assignments")
def list_assignments(db: Session = Depends(get_db), actor: User = _soc):
    ids = _visible_user_ids(db, actor)
    mine = {f["id"] for f in list_fences(db, actor)}
    rows = db.query(GeofenceAssignment).filter(GeofenceAssignment.user_id.in_(ids)).all()
    return [{"user_id": u.id, "username": u.username,
             "fence_ids": [r.fence_id for r in rows if r.user_id == u.id and r.fence_id in mine]}
            for u in db.query(User).filter(User.id.in_(ids)).order_by(User.username)]


@router.put("/assignments/{user_id}")
def assign(user_id: int, body: AssignIn, db: Session = Depends(get_db), actor: User = _soc):
    _target(db, actor, user_id)
    mine = {f["id"] for f in list_fences(db, actor)}
    if not set(body.fence_ids) <= mine:
        raise HTTPException(404, "Boundary not found")
    db.query(GeofenceAssignment).filter(
        GeofenceAssignment.user_id == user_id, GeofenceAssignment.fence_id.in_(mine)).delete()
    db.add_all(GeofenceAssignment(user_id=user_id, fence_id=i) for i in set(body.fence_ids))
    _log(db, user_id, "GEOFENCE_ASSIGNED", f"{actor.username} set boundaries {sorted(set(body.fence_ids))}")
    db.commit()
    return {"message": "Saved"}


@router.get("/requests")
def list_requests(db: Session = Depends(get_db), actor: User = _soc):
    rows = (db.query(GeofenceRequest, User.username).join(User, User.id == GeofenceRequest.user_id)
            .filter(GeofenceRequest.user_id.in_(_visible_user_ids(db, actor)))
            .order_by(GeofenceRequest.id.desc()).limit(50))
    return [{"id": r.id, "username": name, "status": r.status, "latitude": r.latitude,
             "longitude": r.longitude, "created_at": r.created_at.isoformat() + "Z"} for r, name in rows]


@router.post("/requests/{request_id}")
def decide(request_id: int, body: DecisionIn, db: Session = Depends(get_db), actor: User = _soc):
    row = db.get(GeofenceRequest, request_id)
    if not row:
        raise HTTPException(404, "Request not found")
    _target(db, actor, row.user_id)
    if row.user_id == actor.id:
        raise HTTPException(403, "You cannot approve your own request")
    if row.status != "pending":
        raise HTTPException(409, "Already decided")
    row.status = "approved" if body.approve else "denied"
    row.decided_by = actor.id
    if body.approve:
        row.approved_until = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=body.hours)
    _log(db, row.user_id, "GEOFENCE_DECISION", f"{actor.username} {row.status} an outside-boundary request")
    db.commit()
    return {"message": row.status}


@router.get("/me")
def my_status(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return {"fenced": bool(fences_for(db, user.id))}


@router.post("/ping")
def ping(body: PingIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """The signed-in browser reports where it is. Outside means signed out."""
    if allowed_here(db, user.id, body.location):
        return {"inside": True}
    raise_request(db, user.id, body.location)
    user.tokens_valid_after = datetime.now(timezone.utc) + timedelta(seconds=1)
    db.query(ActiveSession).filter(ActiveSession.user_id == user.id).update({"is_active": False})
    _log(db, user.id, "GEOFENCE_LOGOUT", "Signed out: outside the work boundary")
    db.commit()
    return {"inside": False}
