"""Sign in with Google or Microsoft (OpenID Connect). Off until configured in .env."""
import hmac
import json
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional
from urllib.parse import urlencode
from urllib.request import urlopen

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.revoked_token import RevokedToken
from app.models.user import User
from app.routes.auth import LoginRequest, TokenResponse, _sign_in
from app.routes.geofence import Location

router = APIRouter(prefix="/sso", tags=["Single sign-on"])


def _providers() -> dict:
    found = {}
    if settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET:
        found["google"] = {
            "id": settings.GOOGLE_CLIENT_ID, "secret": settings.GOOGLE_CLIENT_SECRET,
            "auth": "https://accounts.google.com/o/oauth2/v2/auth",
            "token": "https://oauth2.googleapis.com/token",
            "keys": "https://www.googleapis.com/oauth2/v3/certs",
            "issuer": "https://accounts.google.com"}
    tenant = settings.MICROSOFT_TENANT_ID
    # One named tenant only: with "common", anyone's tenant could claim any email.
    if settings.MICROSOFT_CLIENT_ID and settings.MICROSOFT_CLIENT_SECRET and len(tenant) == 36:
        base = f"https://login.microsoftonline.com/{tenant}"
        found["microsoft"] = {
            "id": settings.MICROSOFT_CLIENT_ID, "secret": settings.MICROSOFT_CLIENT_SECRET,
            "auth": f"{base}/oauth2/v2.0/authorize", "token": f"{base}/oauth2/v2.0/token",
            "keys": f"{base}/discovery/v2.0/keys", "issuer": f"{base}/v2.0"}
    return found


def _provider(name: str) -> dict:
    if name not in _providers():
        raise HTTPException(404, "This sign-in method is not set up.")
    return _providers()[name]


def _sign(data: dict, seconds: int) -> str:
    data = {**data, "exp": datetime.now(timezone.utc) + timedelta(seconds=seconds)}
    return jwt.encode(data, settings.SECRET_KEY, algorithm="HS256")


def _read(token: str, purpose: str) -> dict:
    claims = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
    if claims.get("purpose") != purpose:
        raise jwt.InvalidTokenError("wrong purpose")
    return claims


def _callback_url(name: str) -> str:
    return f"{settings.SSO_BASE_URL.rstrip('/')}/api/v1/sso/{name}/callback"


def _home(query: str) -> RedirectResponse:
    return RedirectResponse(f"{settings.SSO_BASE_URL.rstrip('/')}/?{query}", status_code=303)


def verified_email(name: str, code: str, nonce: str) -> str:
    """Swap the code for an ID token and check its signature, audience, issuer and nonce."""
    p = _provider(name)
    body = urlencode({"grant_type": "authorization_code", "code": code, "client_id": p["id"],
                      "client_secret": p["secret"], "redirect_uri": _callback_url(name)}).encode()
    with urlopen(p["token"], data=body, timeout=10) as res:
        id_token = json.load(res)["id_token"]
    key = jwt.PyJWKClient(p["keys"]).get_signing_key_from_jwt(id_token).key
    claims = jwt.decode(id_token, key, algorithms=["RS256"], audience=p["id"], issuer=p["issuer"])
    if claims.get("nonce") != nonce:
        raise jwt.InvalidTokenError("nonce mismatch")
    if name == "google" and claims.get("email_verified") is not True:
        raise jwt.InvalidTokenError("email not verified")
    return (claims.get("email") or claims.get("preferred_username") or "").lower()


@router.get("/providers")
def providers():
    return list(_providers())


@router.get("/{name}/start")
def start(name: str):
    p = _provider(name)
    state, nonce = secrets.token_urlsafe(24), secrets.token_urlsafe(24)
    reply = RedirectResponse(p["auth"] + "?" + urlencode({
        "client_id": p["id"], "response_type": "code", "scope": "openid email",
        "redirect_uri": _callback_url(name), "state": state, "nonce": nonce}), status_code=303)
    reply.set_cookie("tg_sso", _sign({"purpose": "sso_state", "state": state, "nonce": nonce, "p": name}, 600),
                     max_age=600, httponly=True, samesite="lax",
                     secure=settings.SSO_BASE_URL.startswith("https"))
    return reply


@router.get("/{name}/callback")
def callback(name: str, request: Request, code: str = "", state: str = "", db: Session = Depends(get_db)):
    try:
        saved = _read(request.cookies.get("tg_sso", ""), "sso_state")
        if saved["p"] != name or not hmac.compare_digest(saved["state"], state):
            raise jwt.InvalidTokenError("state mismatch")
        email = verified_email(name, code, saved["nonce"])
    except Exception:
        return _home("sso_error=Sign-in+failed.+Please+try+again.")
    domain = email.rpartition("@")[2]
    allowed = [d.strip().lower() for d in settings.SSO_ALLOWED_DOMAINS.split(",") if d.strip()]
    user = db.query(User).filter(User.email.ilike(email.replace("_", "\\_"), escape="\\")).first()
    # Existing accounts only, on company domains you list.
    if domain not in allowed or not user:
        return _home("sso_error=No+account+is+set+up+for+this+sign-in.")
    ticket = _sign({"purpose": "sso_ticket", "uid": user.id, "jti": str(uuid.uuid4()), "state": state}, 120)
    return _home("sso=" + ticket)


class Ticket(BaseModel):
    ticket: str
    timezone: Optional[str] = None
    location: Optional[Location] = None


@router.post("/complete", response_model=TokenResponse)
def complete(body: Ticket, request: Request, db: Session = Depends(get_db)):
    failed = HTTPException(401, "That sign-in link expired. Please try again.")
    try:
        claims = _read(body.ticket, "sso_ticket")
        # The ticket only works in the browser that started the sign-in.
        if _read(request.cookies.get("tg_sso", ""), "sso_state")["state"] != claims["state"]:
            raise failed
    except jwt.PyJWTError:
        raise failed
    if db.query(RevokedToken).filter(RevokedToken.jti == claims["jti"]).first():
        raise failed
    user = db.get(User, claims["uid"])
    if not user:
        raise failed
    data = LoginRequest(username=user.username, password="", timezone=body.timezone, location=body.location)
    result = _sign_in(data, request, db, verified_user=user)
    db.add(RevokedToken(jti=claims["jti"], expires_at=datetime.now(timezone.utc) + timedelta(minutes=5)))
    db.commit()                                  # one use only
    return result
