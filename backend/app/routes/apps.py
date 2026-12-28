# routes/apps.py — OAuth / OIDC Application management endpoints.
#
# SaaS model:
#   Any authenticated user can register an app (status: pending)
#   Admin can approve / reject apps
#   Owner sees their own apps; admin sees all
#
# Endpoints:
#   GET    /api/v1/apps                         — list (own apps; admin sees all)
#   POST   /api/v1/apps                         — register new app
#   GET    /api/v1/apps/{id}                    — get app detail
#   PATCH  /api/v1/apps/{id}                    — update name/URIs/description
#   DELETE /api/v1/apps/{id}                    — delete app (owner or admin)
#   POST   /api/v1/apps/{id}/rotate-secret      — regenerate client secret
#   POST   /api/v1/apps/{id}/approve            — admin: approve pending app
#   POST   /api/v1/apps/{id}/reject             — admin: reject pending app
#   GET    /api/v1/apps/{id}/sessions           — active OAuth sessions for this app
#   GET    /api/v1/apps/{id}/analytics          — usage analytics for this app

import json
import secrets
import uuid
from urllib.parse import urlparse
from datetime import datetime, timezone, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from passlib.context import CryptContext
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.models.oauth_app import OAuthApp, OAuthCode
from app.models.user import User, UserRole
from app.utils.security import get_current_user, require_superadmin

router = APIRouter(prefix="/apps", tags=["OAuth Applications"])

_pwd        = CryptContext(schemes=["bcrypt"], deprecated="auto")
_admin_dep  = Depends(require_superadmin)
_auth_dep   = Depends(get_current_user)


# ── Schemas ───────────────────────────────────────────────────────────────────

class AppCreate(BaseModel):
    name:          str
    description:   Optional[str] = None
    redirect_uris: List[str]
    scopes:        str = "openid profile trust_score"


class AppUpdate(BaseModel):
    name:          Optional[str]       = None
    description:   Optional[str]       = None
    redirect_uris: Optional[List[str]] = None
    scopes:        Optional[str]       = None


# ── List & Create ─────────────────────────────────────────────────────────────

@router.get("")
def list_apps(
    db:           Session = Depends(get_db),
    current_user: User    = _auth_dep,
):
    """
    List OAuth applications.
    Admin sees all apps; regular users see only their own.
    """
    q = db.query(OAuthApp)
    if not current_user.is_superadmin:
        q = q.filter(OAuthApp.owner_id == current_user.id)
    apps = q.order_by(OAuthApp.created_at.desc()).all()
    return [_serialize(a) for a in apps]


@router.post("", status_code=status.HTTP_201_CREATED)
def register_app(
    body:         AppCreate,
    db:           Session = Depends(get_db),
    current_user: User    = _auth_dep,
):
    """
    Register a new OAuth/OIDC application.
    Status starts as 'pending' until an admin approves.
    Returns client_id + client_secret — the secret is shown ONLY ONCE.
    """
    if not body.redirect_uris:
        raise HTTPException(status_code=400, detail="At least one redirect_uri is required")
    _check_redirects(body.redirect_uris)

    raw_secret = f"tgs_{secrets.token_urlsafe(32)}"
    client_id  = f"tg_{uuid.uuid4().hex[:24]}"

    app = OAuthApp(
        name               = body.name.strip(),
        description        = body.description,
        client_id          = client_id,
        client_secret_hash = _pwd.hash(raw_secret),
        redirect_uris_json = json.dumps([u.strip() for u in body.redirect_uris]),
        scopes             = body.scopes,
        owner_id           = current_user.id,
        approval_status    = "pending",
    )
    db.add(app)
    db.commit()
    db.refresh(app)

    return {
        **_serialize(app),
        "client_secret": raw_secret,  # ← one-time reveal
    }


# ── Read / Update / Delete ────────────────────────────────────────────────────

@router.get("/{app_id}")
def get_app(
    app_id:       int,
    db:           Session = Depends(get_db),
    current_user: User    = _auth_dep,
):
    app = _get_or_404(db, app_id)
    _check_owner_or_admin(app, current_user)
    return _serialize(app)


@router.patch("/{app_id}")
def update_app(
    app_id:       int,
    body:         AppUpdate,
    db:           Session = Depends(get_db),
    current_user: User    = _auth_dep,
):
    app = _get_or_404(db, app_id)
    _check_owner_or_admin(app, current_user)
    if body.name          is not None: app.name               = body.name.strip()
    if body.description   is not None: app.description        = body.description
    if body.redirect_uris is not None:
        _check_redirects(body.redirect_uris)
        app.approval_status = "pending"   # changed addresses need a new review
    if body.redirect_uris is not None: app.redirect_uris_json = json.dumps(body.redirect_uris)
    if body.scopes        is not None: app.scopes             = body.scopes
    db.commit()
    db.refresh(app)
    return _serialize(app)


@router.delete("/{app_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_app(
    app_id:       int,
    db:           Session = Depends(get_db),
    current_user: User    = _auth_dep,
):
    app = _get_or_404(db, app_id)
    _check_owner_or_admin(app, current_user)
    db.delete(app)
    db.commit()


# ── Secret Rotation ───────────────────────────────────────────────────────────

@router.post("/{app_id}/rotate-secret")
def rotate_secret(
    app_id:       int,
    db:           Session = Depends(get_db),
    current_user: User    = _auth_dep,
):
    """Regenerate client secret. Old secret is immediately invalidated."""
    app = _get_or_404(db, app_id)
    _check_owner_or_admin(app, current_user)
    raw_secret = f"tgs_{secrets.token_urlsafe(32)}"
    app.client_secret_hash = _pwd.hash(raw_secret)
    db.commit()
    return {"client_id": app.client_id, "client_secret": raw_secret}


# ── Admin Approval ────────────────────────────────────────────────────────────

@router.post("/{app_id}/approve")
def approve_app(
    app_id:       int,
    db:           Session = Depends(get_db),
    current_user: User    = _admin_dep,
):
    """Admin: approve a pending application."""
    app = _get_or_404(db, app_id)
    if app.approval_status != "pending":
        raise HTTPException(status_code=400, detail=f"App is already '{app.approval_status}'")
    app.approval_status = "approved"
    app.approved_by     = current_user.id
    db.commit()
    return _serialize(app)


@router.post("/{app_id}/reject")
def reject_app(
    app_id:       int,
    db:           Session = Depends(get_db),
    current_user: User    = _admin_dep,
):
    """Admin: reject a pending application."""
    app = _get_or_404(db, app_id)
    app.approval_status = "rejected"
    app.is_active       = False
    db.commit()
    return _serialize(app)


# ── Per-App Analytics ─────────────────────────────────────────────────────────

@router.get("/{app_id}/sessions")
def get_app_sessions(
    app_id:       int,
    db:           Session = Depends(get_db),
    current_user: User    = _auth_dep,
):
    """Return active OAuth sessions issued for this application."""
    app = _get_or_404(db, app_id)
    _check_owner_or_admin(app, current_user)

    # Active codes = codes issued in the last 24h (proxy for active sessions)
    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
    codes = (
        db.query(OAuthCode)
        .filter(
            OAuthCode.app_id    == app_id,
            OAuthCode.used      == True,
            OAuthCode.created_at >= cutoff,
        )
        .order_by(OAuthCode.created_at.desc())
        .limit(50)
        .all()
    )
    return [
        {
            "code_id":    c.id,
            "user_id":    c.user_id,
            "username":   c.user.username if c.user else None,
            "scope":      c.scope,
            "created_at": c.created_at.isoformat() if c.created_at else None,
        }
        for c in codes
    ]


@router.get("/{app_id}/analytics")
def get_app_analytics(
    app_id:       int,
    db:           Session = Depends(get_db),
    current_user: User    = _auth_dep,
):
    """Usage analytics for the application."""
    app = _get_or_404(db, app_id)
    _check_owner_or_admin(app, current_user)

    now    = datetime.now(timezone.utc)
    day    = now - timedelta(hours=24)
    week   = now - timedelta(days=7)
    month  = now - timedelta(days=30)

    total_codes = db.query(OAuthCode).filter(OAuthCode.app_id == app_id).count()
    logins_24h  = db.query(OAuthCode).filter(OAuthCode.app_id == app_id, OAuthCode.created_at >= day).count()
    logins_7d   = db.query(OAuthCode).filter(OAuthCode.app_id == app_id, OAuthCode.created_at >= week).count()
    logins_30d  = db.query(OAuthCode).filter(OAuthCode.app_id == app_id, OAuthCode.created_at >= month).count()
    unique_users = db.query(func.count(func.distinct(OAuthCode.user_id))).filter(OAuthCode.app_id == app_id).scalar()

    return {
        "total_logins":  total_codes,
        "logins_24h":    logins_24h,
        "logins_7d":     logins_7d,
        "logins_30d":    logins_30d,
        "unique_users":  unique_users or 0,
    }


# ── Helpers ───────────────────────────────────────────────────────────────────

def _check_redirects(uris: list) -> None:
    for uri in uris:
        parts = urlparse(uri.strip())
        local = parts.scheme == "http" and parts.hostname in ("localhost", "127.0.0.1")
        if not (local or (parts.scheme == "https" and parts.hostname)) or parts.fragment:
            raise HTTPException(status_code=400, detail="Redirect addresses must use https.")


def _get_or_404(db: Session, app_id: int) -> OAuthApp:
    app = db.query(OAuthApp).filter(OAuthApp.id == app_id).first()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    return app


def _check_owner_or_admin(app: OAuthApp, user: User):
    if not user.is_superadmin and app.owner_id != user.id:
        raise HTTPException(status_code=403, detail="Access denied")


def _serialize(app: OAuthApp) -> dict:
    return {
        "id":              app.id,
        "name":            app.name,
        "description":     app.description,
        "client_id":       app.client_id,
        "redirect_uris":   json.loads(app.redirect_uris_json or "[]"),
        "scopes":          app.scopes,
        "approval_status": app.approval_status,
        "is_active":       app.is_active,
        "owner_id":        app.owner_id,
        "created_at":      app.created_at.isoformat() if app.created_at else None,
    }
