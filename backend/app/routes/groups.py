# routes/groups.py — Workspace groups (Phase 0).
#
#   GET    /api/v1/orgs/{org_id}/groups
#   POST   /api/v1/orgs/{org_id}/groups
#   DELETE /api/v1/orgs/{org_id}/groups/{group_id}
#   POST   /api/v1/orgs/{org_id}/groups/{group_id}/members   {user_id}
#   DELETE /api/v1/orgs/{org_id}/groups/{group_id}/members/{user_id}

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import Optional

from app.database import get_db
from app.models.organization import OrgMembership
from app.models.group import Group, GroupMembership
from app.models.user import User
from app.utils.security import get_current_user

router = APIRouter(prefix="/orgs", tags=["Groups"])


class GroupCreate(BaseModel):
    name: str
    description: Optional[str] = None


class GroupMemberAdd(BaseModel):
    user_id: int


def _require_admin(db, org_id, user_id):
    m = db.query(OrgMembership).filter(
        OrgMembership.org_id == org_id, OrgMembership.user_id == user_id).first()
    if not m or m.role not in ("owner", "admin"):
        raise HTTPException(status_code=403, detail="Organization admin access required")


@router.get("/{org_id}/groups")
def list_groups(org_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
    _require_admin(db, org_id, user.id)
    groups = db.query(Group).filter(Group.org_id == org_id).all()
    out = []
    for g in groups:
        members = db.query(GroupMembership, User).join(User, GroupMembership.user_id == User.id)\
                    .filter(GroupMembership.group_id == g.id).all()
        out.append({
            "id": g.id, "name": g.name, "description": g.description,
            "member_count": len(members),
            "members": [{"user_id": u.id, "username": u.username} for _, u in members],
        })
    return out


@router.post("/{org_id}/groups")
def create_group(org_id: int, body: GroupCreate, db: Session = Depends(get_db), user=Depends(get_current_user)):
    _require_admin(db, org_id, user.id)
    g = Group(org_id=org_id, name=body.name, description=body.description)
    db.add(g); db.commit(); db.refresh(g)
    return {"id": g.id, "name": g.name, "description": g.description, "member_count": 0, "members": []}


@router.delete("/{org_id}/groups/{group_id}")
def delete_group(org_id: int, group_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
    _require_admin(db, org_id, user.id)
    g = db.query(Group).filter(Group.id == group_id, Group.org_id == org_id).first()
    if not g:
        raise HTTPException(status_code=404, detail="Group not found")
    db.query(GroupMembership).filter(GroupMembership.group_id == group_id).delete()
    db.delete(g); db.commit()
    return {"message": "Group deleted"}


@router.post("/{org_id}/groups/{group_id}/members")
def add_group_member(org_id: int, group_id: int, body: GroupMemberAdd,
                     db: Session = Depends(get_db), user=Depends(get_current_user)):
    _require_admin(db, org_id, user.id)
    g = db.query(Group).filter(Group.id == group_id, Group.org_id == org_id).first()
    if not g:
        raise HTTPException(status_code=404, detail="Group not found")
    # Must be a workspace member
    if not db.query(OrgMembership).filter(
            OrgMembership.org_id == org_id, OrgMembership.user_id == body.user_id).first():
        raise HTTPException(status_code=400, detail="User is not a workspace member")
    if db.query(GroupMembership).filter(
            GroupMembership.group_id == group_id, GroupMembership.user_id == body.user_id).first():
        return {"message": "Already a member"}
    db.add(GroupMembership(group_id=group_id, user_id=body.user_id)); db.commit()
    return {"message": "Member added"}


@router.delete("/{org_id}/groups/{group_id}/members/{user_id}")
def remove_group_member(org_id: int, group_id: int, user_id: int,
                        db: Session = Depends(get_db), user=Depends(get_current_user)):
    _require_admin(db, org_id, user.id)
    gm = db.query(GroupMembership).filter(
        GroupMembership.group_id == group_id, GroupMembership.user_id == user_id).first()
    if gm:
        db.delete(gm); db.commit()
    return {"message": "Member removed"}
