"""SCIM 2.0 users: an identity provider adds people and removes leavers."""
import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Body, Depends, Header, HTTPException, Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.organization import Organization, OrgMembership
from app.models.scim import ScimDisabled, ScimToken
from app.models.user import AuditLog, User, UserRole
from app.utils.security import hash_password, require_role

router = APIRouter(tags=["SCIM"])
_admin = Depends(require_role(UserRole.admin))
USER_SCHEMA = "urn:ietf:params:scim:schemas:core:2.0:User"


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@router.post("/access/scim-token")
def new_token(db: Session = Depends(get_db), actor: User = _admin):
    membership = db.query(OrgMembership).filter(
        OrgMembership.user_id == actor.id, OrgMembership.role.in_(["owner", "admin"])).first()
    if not membership:
        raise HTTPException(403, "Workspace admin access required.")
    token = "scim_" + secrets.token_urlsafe(32)
    row = db.query(ScimToken).filter(ScimToken.org_id == membership.org_id).first() \
        or ScimToken(org_id=membership.org_id)
    row.token_hash = _hash(token)                 # the previous token stops working
    db.add(row)
    db.add(AuditLog(user_id=actor.id, event_type="SCIM_TOKEN", severity="warning",
                    message=f"{actor.username} created a new directory sync token"))
    db.commit()
    return {"token": token}


def _org(authorization: str = Header(default=""), db: Session = Depends(get_db)) -> Organization:
    token = authorization[7:] if authorization.lower().startswith("bearer ") else ""
    row = token and db.query(ScimToken).filter(ScimToken.token_hash == _hash(token)).first()
    org = row and db.get(Organization, row.org_id)
    if not org or org.is_suspended:
        raise HTTPException(401, "Invalid provisioning token")
    return org


def _members(db, org) -> list:
    """People this sync may manage: in this workspace only, never owners or platform staff."""
    rows = db.query(User).join(OrgMembership, OrgMembership.user_id == User.id).filter(
        OrgMembership.org_id == org.id, OrgMembership.role != "owner").order_by(User.id).all()
    return [u for u in rows if not u.is_superadmin and db.query(OrgMembership).filter(
        OrgMembership.user_id == u.id).count() == 1]


def _find(db, org, user_id: int) -> User:
    for user in _members(db, org):
        if user.id == user_id:
            return user
    raise HTTPException(404, "User not found")


def _view(user: User) -> dict:
    return {"schemas": [USER_SCHEMA], "id": str(user.id), "userName": user.username,
            "active": bool(user.is_active), "emails": [{"value": user.email, "primary": True}],
            "meta": {"resourceType": "User"}}


def _set_active(db, user: User, active: bool) -> None:
    flag = db.query(ScimDisabled).filter(ScimDisabled.user_id == user.id).first()
    if not active and user.is_active:
        user.is_active = False
        user.tokens_valid_after = datetime.now(timezone.utc) + timedelta(seconds=1)
        if not flag:
            db.add(ScimDisabled(user_id=user.id))
        db.add(AuditLog(user_id=user.id, event_type="SCIM_DISABLED", severity="warning",
                        message=f"Directory sync disabled {user.username}"))
    elif active and not user.is_active:
        if not flag:                              # disabled by someone else: leave it
            raise HTTPException(409, "This account was disabled by an administrator")
        user.is_active = True
        db.delete(flag)


def _truth(value) -> bool:
    return str(value).lower() == "true"           # some providers send "False" as text


@router.get("/scim/v2/Users")
def list_users(filter: str = "", startIndex: int = 1, count: int = 100,
               db: Session = Depends(get_db), org: Organization = Depends(_org)):
    users = _members(db, org)
    if filter:
        match = re.fullmatch(r'userName eq "([^"]*)"', filter.strip(), re.IGNORECASE)
        if not match:
            raise HTTPException(400, "Only the userName eq filter is supported")
        users = [u for u in users if u.username.lower() == match[1].lower()]
    start, count = max(startIndex, 1), max(min(count, 200), 0)
    page = users[start - 1:start - 1 + count]
    return {"schemas": ["urn:ietf:params:scim:api:messages:2.0:ListResponse"], "totalResults": len(users),
            "startIndex": start, "itemsPerPage": len(page), "Resources": [_view(u) for u in page]}


@router.get("/scim/v2/Users/{user_id}")
def get_user(user_id: int, db: Session = Depends(get_db), org: Organization = Depends(_org)):
    return _view(_find(db, org, user_id))


@router.post("/scim/v2/Users", status_code=201)
def create_user(body: dict = Body(...), db: Session = Depends(get_db), org: Organization = Depends(_org)):
    name = str(body.get("userName", "")).strip()
    emails = body.get("emails") or []
    email = str(emails[0].get("value", "") if emails else name).strip().lower()
    if not name or len(name) > 100 or "@" not in email:
        raise HTTPException(400, "userName and an email address are required")
    # A workspace may only create accounts on a domain it has proven it owns.
    if not (org.domain_verified and org.domain and email.endswith("@" + org.domain.lower())):
        raise HTTPException(403, "Verify your company domain first; addresses must belong to it")
    if db.query(User).filter((User.username == name) | (User.email == email)).first():
        raise HTTPException(409, "User already exists")
    user = User(username=name, email=email, hashed_password=hash_password(secrets.token_urlsafe(32)),
                role=UserRole.user, email_verified=True)
    db.add(user)
    db.flush()
    db.add(OrgMembership(user_id=user.id, org_id=org.id, role="member"))
    db.add(AuditLog(user_id=user.id, event_type="SCIM_CREATED", severity="info",
                    message=f"Directory sync created {name}"))
    if not _truth(body.get("active", True)):
        _set_active(db, user, False)
    db.commit()
    return _view(user)


@router.patch("/scim/v2/Users/{user_id}")
def patch_user(user_id: int, body: dict = Body(...), db: Session = Depends(get_db),
               org: Organization = Depends(_org)):
    user = _find(db, org, user_id)
    for op in body.get("Operations", []):
        value = op.get("value")
        if str(op.get("op", "")).lower() != "replace":
            continue
        if str(op.get("path", "")).lower() == "active":
            _set_active(db, user, _truth(value))
        elif isinstance(value, dict) and "active" in value:
            _set_active(db, user, _truth(value["active"]))
    db.commit()
    return _view(user)


@router.put("/scim/v2/Users/{user_id}")
def replace_user(user_id: int, body: dict = Body(...), db: Session = Depends(get_db),
                 org: Organization = Depends(_org)):
    user = _find(db, org, user_id)
    _set_active(db, user, _truth(body.get("active", True)))
    db.commit()
    return _view(user)


@router.delete("/scim/v2/Users/{user_id}", status_code=204)
def delete_user(user_id: int, db: Session = Depends(get_db), org: Organization = Depends(_org)):
    _set_active(db, _find(db, org, user_id), False)     # kept, disabled, for the audit trail
    db.commit()
    return Response(status_code=204)
