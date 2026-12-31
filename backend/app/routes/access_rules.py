from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.access_rule import AccessRule
from app.models.organization import OrgMembership
from app.models.user import AuditLog, User, UserRole
from app.utils.security import require_role

router = APIRouter(prefix="/access/rules", tags=["Access rules"])
_admin = Depends(require_role(UserRole.admin))


class RuleIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    condition: Literal["new_device", "outside_hours", "country_is", "role_is"]
    value: str = Field(default="", max_length=40)
    action: Literal["require_mfa", "block"]


def _my_orgs(db, actor) -> list:
    return [m.org_id for m in db.query(OrgMembership).filter(
        OrgMembership.user_id == actor.id, OrgMembership.role.in_(["owner", "admin"]))]


@router.get("")
def list_rules(db: Session = Depends(get_db), actor: User = _admin):
    rows = db.query(AccessRule).filter(AccessRule.org_id.in_(_my_orgs(db, actor))).order_by(AccessRule.id)
    return [{"id": r.id, "name": r.name, "condition": r.condition, "value": r.value, "action": r.action}
            for r in rows]


@router.post("", status_code=201)
def add_rule(body: RuleIn, db: Session = Depends(get_db), actor: User = _admin):
    orgs = _my_orgs(db, actor)
    if not orgs:
        raise HTTPException(403, "Workspace admin access required.")
    if body.condition == "country_is" and (len(body.value) != 2 or not body.value.isalpha()):
        raise HTTPException(400, "Enter a two-letter country code such as IN.")
    if body.condition == "role_is" and body.value not in ("user", "analyst", "admin"):
        raise HTTPException(400, "Role must be user, analyst or admin.")
    db.add(AccessRule(org_id=orgs[0], **body.model_dump()))
    db.add(AuditLog(user_id=actor.id, event_type="ACCESS_RULE", severity="warning",
                    message=f"{actor.username} added rule '{body.name}'"))
    db.commit()
    return {"message": "Rule added"}


@router.delete("/{rule_id}")
def delete_rule(rule_id: int, db: Session = Depends(get_db), actor: User = _admin):
    row = db.get(AccessRule, rule_id)
    if not row or row.org_id not in _my_orgs(db, actor):
        raise HTTPException(404, "Rule not found")
    db.add(AuditLog(user_id=actor.id, event_type="ACCESS_RULE", severity="warning",
                    message=f"{actor.username} removed rule '{row.name}'"))
    db.delete(row)
    db.commit()
    return {"message": "Rule removed"}
