from html import escape
# routes/oauth.py — OAuth 2.0 Authorization Code + OIDC endpoints.
#
# Standard-compliant endpoints (works with any OAuth 2.0 / OIDC client library):
#
#   GET  /oauth/.well-known/openid-configuration  — OIDC discovery document
#   GET  /oauth/authorize                          — show TrustGuard login page
#   POST /oauth/authorize                          — process login → issue auth code
#   POST /oauth/token                              — exchange code → access_token + id_token
#   POST /oauth/introspect                         — live trust check (RFC 7662)
#   GET  /oauth/userinfo                           — OIDC user claims
#
# The /authorize login page is rendered as self-contained HTML (no React needed),
# using the same cyberpunk aesthetic as the main app.

import json
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional
from urllib.parse import urlencode

import jwt
from fastapi import APIRouter, Depends, Form, HTTPException, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.oauth_app import OAuthApp, OAuthCode
from app.models.user import User
from app.routes.auth import LoginRequest, complete_mfa, login
from app.services.anomaly_model import is_anomalous_login
from app.utils.security import verify_password

router = APIRouter(prefix="/oauth", tags=["OAuth 2.0 / OIDC"])
_pwd    = CryptContext(schemes=["bcrypt"], deprecated="auto")
ISSUER  = "TrustGuard-AI"


# ── OIDC Discovery ────────────────────────────────────────────────────────────

@router.get("/.well-known/openid-configuration")
def openid_configuration(request: Request):
    """Standard OIDC Discovery document — tells clients where all endpoints are."""
    base = str(request.base_url).rstrip("/")
    return {
        "issuer":                                 ISSUER,
        "authorization_endpoint":                 f"{base}/oauth/authorize",
        "token_endpoint":                         f"{base}/oauth/token",
        "userinfo_endpoint":                      f"{base}/oauth/userinfo",
        "introspection_endpoint":                 f"{base}/oauth/introspect",
        "response_types_supported":               ["code"],
        "grant_types_supported":                  ["authorization_code"],
        "subject_types_supported":                ["public"],
        "id_token_signing_alg_values_supported":  ["HS256"],
        "scopes_supported":                       ["openid", "profile", "email", "trust_score"],
        "token_endpoint_auth_methods_supported":  ["client_secret_post"],
        "claims_supported": [
            "sub", "iss", "aud", "exp", "iat",
            "name", "email", "trust_score", "risk_level", "anomaly_detected",
        ],
    }


# ── Authorization Endpoint ────────────────────────────────────────────────────

@router.get("/authorize", response_class=HTMLResponse)
def authorize_get(
    client_id:     str,
    redirect_uri:  str,
    response_type: str = "code",
    scope:         str = "openid",
    state:         Optional[str] = None,
    error_msg:     Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Show TrustGuard branded login form when an external app redirects here."""
    app = _validate_client(db, client_id, redirect_uri)
    if isinstance(app, HTMLResponse):
        return app  # error page

    return HTMLResponse(_login_page(
        app_name=app.name,
        client_id=client_id,
        redirect_uri=redirect_uri,
        scope=scope,
        state=state or "",
        error=error_msg,
    ))


@router.post("/authorize")
def authorize_post(
    client_id:    str = Form(...),
    redirect_uri: str = Form(...),
    scope:        str = Form("openid"),
    state:        str = Form(""),
    username:     str = Form(...),
    password:     str = Form(...),
    request:      Request = None,
    db: Session = Depends(get_db),
):
    """Process the login form, verify credentials, and redirect with an auth code."""
    # Validate client
    app = db.query(OAuthApp).filter(
        OAuthApp.client_id     == client_id,
        OAuthApp.approval_status == "approved",
        OAuthApp.is_active     == True,
    ).first()

    if not app or redirect_uri not in app.redirect_uris:
        return HTMLResponse(_error_page("Invalid client_id or redirect_uri."), status_code=400)

    # Same checks as the normal login: lockout, risk score, quarantine and MFA.
    try:
        result = login(LoginRequest(username=username, password=password), request, db)
    except HTTPException as exc:
        return _back_to_form(client_id, redirect_uri, scope, state, str(exc.detail))
    if result.mfa_pending:
        return HTMLResponse(_code_page(result.access_token, client_id, redirect_uri, scope, state))
    return _issue_code(db, app, result.username, scope, redirect_uri, state)


@router.post("/authorize/verify")
def authorize_verify(
    client_id:    str = Form(...),
    redirect_uri: str = Form(...),
    scope:        str = Form("openid"),
    state:        str = Form(""),
    pending:      str = Form(...),
    code:         str = Form(...),
    db: Session = Depends(get_db),
):
    app = _validate_client(db, client_id, redirect_uri)
    if isinstance(app, HTMLResponse):
        return app
    try:
        result = complete_mfa(db, pending, code)
    except HTTPException as exc:
        return _back_to_form(client_id, redirect_uri, scope, state, str(exc.detail))
    return _issue_code(db, app, result.username, scope, redirect_uri, state)


def _back_to_form(client_id, redirect_uri, scope, state, message):
    params = urlencode({"client_id": client_id, "redirect_uri": redirect_uri,
                        "scope": scope, "state": state, "error_msg": message})
    return RedirectResponse(f"/oauth/authorize?{params}", status_code=303)


def _issue_code(db, app, username, scope, redirect_uri, state):
    user = db.query(User).filter(User.username == username).first()
    code = secrets.token_urlsafe(32)    # single use, 10 minutes
    db.add(OAuthCode(code=code, app_id=app.id, user_id=user.id, scope=scope,
                     redirect_uri=redirect_uri, state=state or None,
                     expires_at=datetime.now(timezone.utc) + timedelta(minutes=10)))
    db.commit()
    params = {"code": code, **({"state": state} if state else {})}
    joiner = "&" if "?" in redirect_uri else "?"
    return RedirectResponse(f"{redirect_uri}{joiner}{urlencode(params)}", status_code=302)


def _code_page(pending, client_id, redirect_uri, scope, state) -> str:
    fields = dict(pending=pending, client_id=client_id, redirect_uri=redirect_uri, scope=scope, state=state)
    hidden = "".join(f'<input type="hidden" name="{k}" value="{escape(v)}">' for k, v in fields.items())
    return ('<!DOCTYPE html><meta charset="utf-8"><title>Verification</title>'
            '<form method="post" action="/oauth/authorize/verify">' + hidden +
            '<p>Enter your authenticator, emailed or backup code.</p>'
            '<input name="code" maxlength="9" required autofocus><button>Verify</button></form>')


# ── Token Endpoint ────────────────────────────────────────────────────────────

@router.post("/token")
async def token_endpoint(
    grant_type:    str = Form(...),
    code:          Optional[str] = Form(None),
    redirect_uri:  Optional[str] = Form(None),
    client_id:     str = Form(...),
    client_secret: str = Form(...),
    db: Session = Depends(get_db),
):
    """
    Exchange an authorization code for access_token + id_token.
    The id_token is a signed JWT containing standard OIDC claims + trust_score.
    """
    if grant_type != "authorization_code":
        raise HTTPException(status_code=400, detail="Only grant_type=authorization_code is supported")

    # Validate client credentials
    app = db.query(OAuthApp).filter(
        OAuthApp.client_id       == client_id,
        OAuthApp.approval_status == "approved",
        OAuthApp.is_active       == True,
    ).first()
    if not app or not _pwd.verify(client_secret, app.client_secret_hash):
        raise HTTPException(status_code=401, detail="Invalid client credentials")

    # Validate authorization code
    now = datetime.now(timezone.utc)
    auth_code = db.query(OAuthCode).filter(
        OAuthCode.code   == code,
        OAuthCode.app_id == app.id,
        OAuthCode.used   == False,
    ).first()

    if not auth_code:
        raise HTTPException(status_code=400, detail="Invalid or already-used authorization code")
    if auth_code.expires_at.replace(tzinfo=timezone.utc) < now:
        raise HTTPException(status_code=400, detail="Authorization code has expired")
    if redirect_uri and auth_code.redirect_uri != redirect_uri:
        raise HTTPException(status_code=400, detail="redirect_uri mismatch")

    # Mark code used
    auth_code.used = True
    db.commit()

    # Build trust assessment
    user        = auth_code.user
    anomaly     = is_anomalous_login(now.hour)
    trust_score = settings.INITIAL_TRUST_SCORE
    if anomaly:
        trust_score = max(0, trust_score - settings.ANOMALY_PENALTY)
    risk_level  = _score_to_risk(trust_score)

    # Token timestamps
    iat = int(now.timestamp())
    exp = int((now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)).timestamp())
    jti = str(uuid.uuid4())

    # Access token — carries trust context for introspection
    access_payload = {
        "iss":         ISSUER,
        "sub":         str(user.id),
        "username":    user.username,
        "client_id":   client_id,
        "scope":       auth_code.scope,
        "trust_score": trust_score,
        "risk_level":  risk_level,
        "anomaly":     anomaly,
        "iat":         iat,
        "exp":         exp,
        "jti":         jti,
    }
    access_token = jwt.encode(access_payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)

    # OIDC id_token — standard claims + Zero Trust extensions
    id_payload = {
        "iss":              ISSUER,
        "sub":              str(user.id),
        "aud":              client_id,
        "iat":              iat,
        "exp":              exp,
        # Standard OIDC profile claims
        "name":             user.username,
        "email":            user.email,
        # Zero Trust extensions
        "trust_score":      trust_score,
        "risk_level":       risk_level,
        "anomaly_detected": anomaly,
    }
    id_token = jwt.encode(id_payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)

    return {
        "access_token":     access_token,
        "token_type":       "Bearer",
        "expires_in":       settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        "id_token":         id_token,
        "scope":            auth_code.scope,
        # Zero Trust metadata — immediately useful for access decisions
        "trust_score":      trust_score,
        "risk_level":       risk_level,
        "anomaly_detected": anomaly,
    }


# ── Introspection Endpoint (RFC 7662) ─────────────────────────────────────────

@router.post("/introspect")
async def introspect(
    token:         str = Form(...),
    client_id:     str = Form(...),
    client_secret: str = Form(...),
    db: Session = Depends(get_db),
):
    """
    RFC 7662 token introspection — the key endpoint for continuous Zero Trust monitoring.

    External apps call this on every request (or every N seconds) to get a live
    trust_score for the user session. If trust_score < 30, revoke access immediately.
    """
    # Validate client
    app = db.query(OAuthApp).filter(
        OAuthApp.client_id       == client_id,
        OAuthApp.approval_status == "approved",
        OAuthApp.is_active       == True,
    ).first()
    if not app or not _pwd.verify(client_secret, app.client_secret_hash):
        raise HTTPException(status_code=401, detail="Invalid client credentials")

    # Decode token
    try:
        claims = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except jwt.PyJWTError:
        return {"active": False}

    # Re-evaluate trust score in real-time
    hour        = datetime.now(timezone.utc).hour
    anomaly     = is_anomalous_login(hour)
    trust_score = claims.get("trust_score", settings.INITIAL_TRUST_SCORE)
    if anomaly:
        trust_score = max(0, trust_score - settings.ANOMALY_PENALTY)
    risk_level  = _score_to_risk(trust_score)

    user = db.query(User).filter(User.id == int(claims.get("sub", 0))).first()

    return {
        "active":           True,
        "sub":              claims.get("sub"),
        "username":         claims.get("username"),
        "client_id":        claims.get("client_id"),
        "scope":            claims.get("scope"),
        "exp":              claims.get("exp"),
        "iat":              claims.get("iat"),
        # Live Zero Trust data
        "trust_score":      trust_score,
        "risk_level":       risk_level,
        "anomaly_detected": anomaly,
        "email":            user.email if user else None,
        # Action recommendation
        "allow_access":     trust_score >= settings.SESSION_KILL_THRESHOLD,
    }


# ── UserInfo Endpoint (OIDC) ──────────────────────────────────────────────────

@router.get("/userinfo")
@router.post("/userinfo")
async def userinfo(request: Request, db: Session = Depends(get_db)):
    """
    OIDC UserInfo endpoint.
    Requires: Authorization: Bearer <access_token>
    """
    auth = request.headers.get("Authorization", "")
    if not auth.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Bearer token required")

    token_str = auth.split(" ", 1)[1]
    try:
        claims = jwt.decode(token_str, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    user = db.query(User).filter(User.id == int(claims.get("sub", 0))).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    return {
        "sub":              str(user.id),
        "name":             user.username,
        "email":            user.email,
        "trust_score":      claims.get("trust_score", 100),
        "risk_level":       claims.get("risk_level",  "Low"),
        "anomaly_detected": claims.get("anomaly",     False),
    }


# ── Helpers ───────────────────────────────────────────────────────────────────

def _score_to_risk(score: int) -> str:
    if score >= 75: return "Low"
    if score >= 50: return "Medium"
    if score >= 30: return "High"
    return "Critical"


def _validate_client(db: Session, client_id: str, redirect_uri: str):
    app = db.query(OAuthApp).filter(
        OAuthApp.client_id       == client_id,
        OAuthApp.approval_status == "approved",
        OAuthApp.is_active       == True,
    ).first()
    if not app:
        return HTMLResponse(_error_page("Unknown client_id or application not yet approved."), status_code=400)
    if redirect_uri not in app.redirect_uris:
        return HTMLResponse(_error_page("redirect_uri not registered. Check your app settings in TrustGuard."), status_code=400)
    return app


# ── HTML Pages ────────────────────────────────────────────────────────────────

def _login_page(app_name: str, client_id: str, redirect_uri: str,
                scope: str, state: str, error: Optional[str]) -> str:
    error_html = f'<div class="error-box">⚠ {error}</div>' if error else ""
    scope_chips = "".join(
        f'<span class="chip">{s.strip()}</span>'
        for s in scope.split()
    )
    # Everything here can come from the address bar, so escape it.
    app_name, client_id, redirect_uri, state = map(escape, (app_name, client_id, redirect_uri, state))
    error_html = f'<div class="error-box">⚠ {escape(error)}</div>' if error else ""
    scope_chips = "".join(f'<span class="chip">{escape(s)}</span>' for s in scope.split())
    scope = escape(scope)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>TrustGuard AI — Authorize {app_name}</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link href="https://fonts.googleapis.com/css2?family=Sora:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
  <style>
    *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: 'Sora', sans-serif;
      background: #080e1a;
      color: #e8f4ff;
      min-height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 20px;
      background-image:
        linear-gradient(rgba(0,180,216,0.03) 1px, transparent 1px),
        linear-gradient(90deg, rgba(0,180,216,0.03) 1px, transparent 1px);
      background-size: 40px 40px;
    }}
    .card {{
      background: #0d1526;
      border: 1px solid rgba(0,180,216,0.2);
      border-radius: 18px;
      padding: 44px 40px;
      width: 100%;
      max-width: 440px;
      box-shadow: 0 4px 40px rgba(0,0,0,0.6), 0 0 80px rgba(0,229,160,0.04);
    }}
    .brand {{ text-align: center; margin-bottom: 28px; }}
    .shield {{ width: 54px; height: 54px; margin: 0 auto 16px; display: block; filter: drop-shadow(0 0 16px rgba(0,229,160,0.5)); }}
    .brand h1 {{ font-size: 1.7rem; font-weight: 700; letter-spacing: -0.02em; }}
    .brand h1 span {{ color: #00e5a0; }}
    .brand p {{ font-size: 0.72rem; color: #4d6480; margin-top: 5px; font-family: 'JetBrains Mono', monospace; letter-spacing: 0.1em; text-transform: uppercase; }}
    .app-banner {{
      background: rgba(0,180,216,0.06);
      border: 1px solid rgba(0,180,216,0.18);
      border-radius: 12px;
      padding: 16px 18px;
      margin-bottom: 22px;
      text-align: center;
    }}
    .app-banner .app-name {{ font-size: 1.05rem; font-weight: 600; color: #00b4d8; }}
    .app-banner small {{ font-size: 0.75rem; color: #4d6480; display: block; margin-top: 4px; }}
    .scopes {{ display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 22px; }}
    .chip {{
      font-size: 0.68rem;
      font-family: 'JetBrains Mono', monospace;
      background: rgba(0,229,160,0.08);
      border: 1px solid rgba(0,229,160,0.2);
      color: #00e5a0;
      padding: 3px 10px;
      border-radius: 20px;
      letter-spacing: 0.04em;
    }}
    .error-box {{
      background: rgba(255,45,85,0.1);
      border: 1px solid rgba(255,45,85,0.3);
      border-radius: 8px;
      color: #ff2d55;
      font-size: 0.84rem;
      padding: 10px 14px;
      margin-bottom: 18px;
    }}
    label {{ display: block; font-size: 0.78rem; font-weight: 500; color: #8ba5c5; margin-bottom: 6px; letter-spacing: 0.04em; }}
    input {{
      width: 100%;
      background: #111d33;
      border: 1px solid rgba(0,180,216,0.15);
      border-radius: 8px;
      color: #e8f4ff;
      font-family: 'Sora', sans-serif;
      font-size: 0.95rem;
      padding: 12px 14px;
      outline: none;
      transition: border-color 0.2s;
      margin-bottom: 18px;
    }}
    input:focus {{ border-color: #00b4d8; box-shadow: 0 0 0 3px rgba(0,180,216,0.1); }}
    input::placeholder {{ color: #4d6480; }}
    button {{
      width: 100%;
      background: linear-gradient(135deg, #00b4d8, #00e5a0);
      color: #060d1a;
      font-family: 'Sora', sans-serif;
      font-size: 0.95rem;
      font-weight: 700;
      padding: 14px;
      border: none;
      border-radius: 8px;
      cursor: pointer;
      transition: all 0.2s;
      letter-spacing: 0.02em;
    }}
    button:hover {{ transform: translateY(-1px); box-shadow: 0 6px 24px rgba(0,229,160,0.35); }}
    .footer {{ font-size: 0.72rem; color: #4d6480; text-align: center; margin-top: 20px; line-height: 1.6; }}
    .divider {{ height: 1px; background: rgba(0,180,216,0.1); margin: 22px 0; }}
  </style>
</head>
<body>
  <div class="card">
    <div class="brand">
      <svg class="shield" viewBox="0 0 40 40" fill="none">
        <path d="M20 2L4 9v11c0 9.4 6.8 18.2 16 20.4C29.2 38.2 36 29.4 36 20V9L20 2z" fill="url(#g)"/>
        <path d="M14 20l4 4 8-8" stroke="#fff" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
        <defs>
          <linearGradient id="g" x1="4" y1="2" x2="36" y2="40">
            <stop stop-color="#00e5a0"/>
            <stop offset="1" stop-color="#00b4d8"/>
          </linearGradient>
        </defs>
      </svg>
      <h1>TrustGuard <span>AI</span></h1>
      <p>Zero Trust Identity Provider</p>
    </div>

    <div class="app-banner">
      <div class="app-name">{app_name}</div>
      <small>is requesting access to your account</small>
    </div>

    <div class="scopes">{scope_chips}</div>

    {error_html}

    <form method="POST" action="/oauth/authorize">
      <input type="hidden" name="client_id"    value="{client_id}">
      <input type="hidden" name="redirect_uri" value="{redirect_uri}">
      <input type="hidden" name="scope"        value="{scope}">
      <input type="hidden" name="state"        value="{state}">

      <label for="username">Username</label>
      <input id="username" type="text" name="username" placeholder="your username"
             required autocomplete="username">

      <label for="password">Password</label>
      <input id="password" type="password" name="password" placeholder="••••••••"
             required autocomplete="current-password">

      <button type="submit">Authorize &amp; Continue →</button>
    </form>

    <div class="divider"></div>
    <p class="footer">
      By signing in, you grant <strong style="color:#8ba5c5">{app_name}</strong> access
      to your TrustGuard identity.<br>
      Your session will be continuously monitored with Zero Trust scoring.
    </p>
  </div>
</body>
</html>"""


def _error_page(message: str) -> str:
    message = escape(message)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>TrustGuard AI — Error</title>
  <link href="https://fonts.googleapis.com/css2?family=Sora:wght@400;600&display=swap" rel="stylesheet">
  <style>
    *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: 'Sora', sans-serif;
      background: #080e1a;
      color: #e8f4ff;
      min-height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 20px;
    }}
    .card {{
      background: #0d1526;
      border: 1px solid rgba(255,45,85,0.3);
      border-radius: 18px;
      padding: 48px 40px;
      max-width: 420px;
      text-align: center;
      box-shadow: 0 0 40px rgba(255,45,85,0.08);
    }}
    .icon {{ font-size: 3rem; margin-bottom: 18px; }}
    h2 {{ color: #ff2d55; font-size: 1.4rem; margin-bottom: 12px; }}
    p {{ color: #8ba5c5; font-size: 0.88rem; line-height: 1.6; }}
  </style>
</head>
<body>
  <div class="card">
    <div class="icon">🚫</div>
    <h2>Authorization Error</h2>
    <p>{message}</p>
  </div>
</body>
</html>"""
