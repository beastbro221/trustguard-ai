# routes/mvp.py — MVP user-facing read endpoints.
#
#   GET /api/v1/user/profile  — authenticated user's profile + current device
#   GET /api/v1/trust-score   — current trust score + risk level
#   GET /api/v1/sessions      — own sessions (admins see all)
#   GET /api/v1/alerts        — own risk events / alerts (admins see all)
#   GET /api/v1/audit-logs    — own audit log entries (admins see all)
#
# End users see only their own data; admins see all (multi-user isolation).

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User, UserRole, ActiveSession, AuditLog
from app.models.organization import OrgMembership
from app.models.risk_event import RiskEvent
from app.services import mvp_trust
from app.utils.security import get_current_user

router = APIRouter(tags=["MVP"])


def _is_admin(user: User) -> bool:
    return user.role == UserRole.admin


def _is_soc(user: User) -> bool:
    """Admins and analysts both get workspace-wide visibility."""
    return user.role in (UserRole.admin, UserRole.analyst)


def _visible_user_ids(db: Session, user: User) -> list:
    """
    Tenant-scoped visibility.

    Regular users see only themselves. Admins and analysts (SOC) see every
    member of the organizations they belong to — NEVER the whole platform.
    """
    if not _is_soc(user):
        return [user.id]

    org_ids = [m.org_id for m in db.query(OrgMembership).filter(
        OrgMembership.user_id == user.id
    ).all()]
    if not org_ids:
        return [user.id]

    member_ids = [m.user_id for m in db.query(OrgMembership).filter(
        OrgMembership.org_id.in_(org_ids)
    ).all()]
    # Always include the admin themselves.
    return list(set(member_ids) | {user.id})


def _latest_session(db: Session, user_id: int):
    return (
        db.query(ActiveSession)
        .filter(ActiveSession.user_id == user_id)
        .order_by(ActiveSession.created_at.desc())
        .first()
    )


@router.get("/user/profile")
def user_profile(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Return the authenticated user's profile and current device context."""
    session = _latest_session(db, user.id)
    return {
        "id":         user.id,
        "username":   user.username,
        "email":      user.email,
        "role":       user.role.value,
        "is_active":  user.is_active,
        "is_superadmin": bool(getattr(user, "is_superadmin", False)),
        "is_quarantined": bool(getattr(user, "is_quarantined", False)),
        "last_login": user.last_login.isoformat() if user.last_login else None,
        "device":     session.device if session else None,
        "country":    session.country if session else None,
        "ip_address": session.ip_address if session else None,
    }


@router.get("/trust-score")
def trust_score(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Return the user's current trust score, risk level, and adaptive decision."""
    session = _latest_session(db, user.id)
    if not session:
        # No assessment yet — base value.
        return {
            "trust_score": 100,
            "risk_level":  "Low",
            "decision":    "allow",
            "last_login":  user.last_login.isoformat() if user.last_login else None,
        }
    score = int(session.trust_score)
    return {
        "trust_score": score,
        "risk_level":  session.risk_level,
        "decision":    mvp_trust.decide(score),
        "device":      session.device,
        "country":     session.country,
        "last_login":  session.created_at.isoformat() if session.created_at else None,
    }


@router.get("/sessions")
def list_sessions(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """List sessions — own for users, all workspace members for admins."""
    visible = _visible_user_ids(db, user)
    rows = (
        db.query(ActiveSession, User)
        .join(User, ActiveSession.user_id == User.id)
        .filter(ActiveSession.user_id.in_(visible))
        .order_by(ActiveSession.created_at.desc())
        .limit(200)
        .all()
    )
    return [
        {
            "id":          s.id,
            "username":    u.username,
            "trust_score": int(s.trust_score),
            "risk_level":  s.risk_level,
            "ip_address":  s.ip_address,
            "device":      s.device,
            "country":     s.country,
            "is_active":   s.is_active,
            "created_at":  s.created_at.isoformat() if s.created_at else None,
        }
        for s, u in rows
    ]


@router.get("/alerts")
def list_alerts(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """List alerts (risk events) — own for users, workspace members for admins."""
    visible = _visible_user_ids(db, user)
    rows = (
        db.query(RiskEvent, User)
        .join(User, RiskEvent.user_id == User.id)
        .filter(RiskEvent.user_id.in_(visible))
        .order_by(RiskEvent.timestamp.desc())
        .limit(200)
        .all()
    )
    return [
        {
            "id":          e.id,
            "username":    u.username,
            "risk_type":   e.risk_type,
            "severity":    e.severity,
            "message":     e.message,
            "trust_score": e.trust_score,
            "timestamp":   e.timestamp.isoformat() if e.timestamp else None,
        }
        for e, u in rows
    ]


@router.post("/sessions/logout-all")
def logout_all(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Sign out everywhere — deactivate all of the user's sessions and revoke JWTs."""
    sessions = db.query(ActiveSession).filter(
        ActiveSession.user_id == user.id,
        ActiveSession.is_active == True,
    ).all()
    killed = 0
    for s in sessions:
        s.is_active = False
        killed += 1
    user.tokens_valid_after = datetime.now(timezone.utc)
    db.add(AuditLog(user_id=user.id, event_type="LOGOUT",
                    severity="warning", message=f"Logout everywhere — {killed} session(s) ended"))
    db.commit()
    return {"message": "Signed out of all sessions.", "sessions_ended": killed}


@router.get("/devices")
def my_devices(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """
    The user's device registry (real fingerprint-based DeviceProfile rows),
    enriched with the current device and recent session context. Falls back to
    session-derived devices for accounts that predate the registry.
    """
    from app.models.device import DeviceProfile

    rows = (
        db.query(ActiveSession)
        .filter(ActiveSession.user_id == user.id)
        .order_by(ActiveSession.created_at.desc())
        .all()
    )
    current_label = (f"{rows[0].device}") if rows else None
    last_seen_by_label = {}
    country_by_label = {}
    for s in rows:
        lbl = s.device or "Unknown Device"
        if lbl not in last_seen_by_label:
            last_seen_by_label[lbl] = s.created_at.isoformat() if s.created_at else None
            country_by_label[lbl] = s.country

    profiles = db.query(DeviceProfile).filter(DeviceProfile.user_id == user.id).all()
    if profiles:
        out = []
        for d in profiles:
            label = f"{d.browser_name} on {d.os_name}"
            status = "blocked" if d.trust_level == "blocked" else (
                "current" if label == current_label else
                ("trusted" if d.trust_level == "trusted" else "unknown"))
            out.append({
                "id": d.id, "device": label, "device_hash": d.device_hash,
                "os": f"{d.os_name} {d.os_version}".strip(), "device_type": d.device_type,
                "trust_level": d.trust_level, "status": status,
                "login_count": d.login_count, "country": country_by_label.get(label),
                "is_current": label == current_label,
                "last_seen": d.last_seen.isoformat() if d.last_seen else last_seen_by_label.get(label),
            })
        return out

    # Fallback: session-derived (legacy accounts)
    devices = {}
    for s in rows:
        label = s.device or "Unknown Device"
        if label not in devices:
            devices[label] = {"device": label, "country": s.country, "ip_address": s.ip_address,
                              "login_count": 0, "last_seen": s.created_at.isoformat() if s.created_at else None,
                              "is_current": label == current_label, "status": "trusted"}
        devices[label]["login_count"] += 1
    out = list(devices.values())
    for d in out:
        d["status"] = "current" if d["is_current"] else ("trusted" if d["login_count"] > 1 else "unknown")
    return out


@router.get("/graph")
def trust_graph(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """
    Identity Trust Graph for the admin's workspace.

    Returns nodes (users, devices, sessions, applications) and the edges that
    connect them, with risk annotations. Devices shared across multiple users
    are single shared nodes — surfacing lateral-movement / risk-propagation paths.
    """
    from app.models.oauth_app import OAuthApp

    visible = _visible_user_ids(db, user)
    users = db.query(User).filter(User.id.in_(visible)).all()

    nodes = []
    edges = []
    device_nodes = {}   # device label -> node id
    device_users = {}   # device label -> set(user_id)

    for u in users:
        # Latest session trust for the user node
        latest = (
            db.query(ActiveSession)
            .filter(ActiveSession.user_id == u.id)
            .order_by(ActiveSession.created_at.desc())
            .first()
        )
        trust = int(latest.trust_score) if latest else 100
        risk = mvp_trust.risk_level(trust)
        alert_count = db.query(RiskEvent).filter(RiskEvent.user_id == u.id).count()

        uid = f"user:{u.id}"
        nodes.append({
            "id": uid, "type": "user", "label": u.username,
            "trust": trust, "risk": risk, "alerts": alert_count, "email": u.email,
        })

        # Sessions (most recent few) + devices
        sessions = (
            db.query(ActiveSession)
            .filter(ActiveSession.user_id == u.id)
            .order_by(ActiveSession.created_at.desc())
            .limit(5)
            .all()
        )
        for s in sessions:
            label = s.device or "Unknown Device"
            if label not in device_nodes:
                did = f"device:{label}"
                device_nodes[label] = did
                device_users[label] = set()
                nodes.append({"id": did, "type": "device", "label": label, "country": s.country})
            device_users[label].add(u.id)
            edges.append({"source": uid, "target": device_nodes[label], "kind": "uses", "risk": False})

            if s.is_active:
                sid = f"session:{s.id}"
                srisk = int(s.trust_score) < 50
                nodes.append({
                    "id": sid, "type": "session", "label": f"Session #{s.id}",
                    "trust": int(s.trust_score), "risk": s.risk_level, "country": s.country,
                })
                edges.append({"source": uid, "target": sid, "kind": "active", "risk": srisk})

        # Applications owned by the user
        for a in db.query(OAuthApp).filter(OAuthApp.owner_id == u.id).all():
            aid = f"app:{a.id}"
            nodes.append({"id": aid, "type": "app", "label": a.name, "status": a.approval_status})
            edges.append({"source": uid, "target": aid, "kind": "access", "risk": False})

    # Mark devices shared by >1 user as risk-propagation hotspots
    shared = 0
    for label, users_set in device_users.items():
        if len(users_set) > 1:
            shared += 1
            for n in nodes:
                if n["id"] == device_nodes[label]:
                    n["shared"] = True
            for e in edges:
                if e["target"] == device_nodes[label]:
                    e["risk"] = True

    # ── Phase 4: risk propagation ────────────────────────────────────────────
    # A user sharing a device with a high-risk user inherits propagated risk.
    high_risk_users = {n["id"] for n in nodes if n["type"] == "user" and n.get("risk") == "High"}
    propagated = 0
    for label, users_set in device_users.items():
        if len(users_set) < 2:
            continue
        member_node_ids = {f"user:{uid}" for uid in users_set}
        if member_node_ids & high_risk_users:
            for n in nodes:
                if n["type"] == "user" and n["id"] in member_node_ids and n["id"] not in high_risk_users:
                    if not n.get("propagated_risk"):
                        n["propagated_risk"] = True
                        n["propagation_via"] = label
                        propagated += 1

    return {
        "nodes": nodes,
        "edges": edges,
        "stats": {
            "users": len(users),
            "devices": len(device_nodes),
            "shared_devices": shared,
            "propagated_risk_users": propagated,
            "nodes": len(nodes),
            "edges": len(edges),
        },
    }


@router.get("/explainability")
def explainability(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """
    AI Explainability — for each risky session in the workspace, explain WHY the
    trust decision was made: contributing factors, model confidence, the
    recommended action, and a short per-user risk timeline.
    """
    import json as _json
    visible = _visible_user_ids(db, user)

    sessions = (
        db.query(ActiveSession, User)
        .join(User, ActiveSession.user_id == User.id)
        .filter(ActiveSession.user_id.in_(visible))
        .order_by(ActiveSession.created_at.desc())
        .limit(60)
        .all()
    )

    # Per-user timeline of recent trust scores (oldest→newest)
    timelines = {}
    for uid in visible:
        pts = (
            db.query(ActiveSession.trust_score, ActiveSession.created_at)
            .filter(ActiveSession.user_id == uid)
            .order_by(ActiveSession.created_at.desc())
            .limit(12)
            .all()
        )
        timelines[uid] = [
            {"score": int(p[0]), "t": p[1].isoformat() if p[1] else None}
            for p in reversed(pts)
        ]

    out = []
    for s, u in sessions:
        score = int(s.trust_score)
        decision = mvp_trust.decide(score)
        try:
            parsed = _json.loads(s.factors_json) if s.factors_json else {}
        except Exception:
            parsed = {}
        breakdown = parsed.get("breakdown", [])
        active_factors = [k for k, v in (parsed.get("factors") or {}).items() if v]

        # Only surface sessions that actually carry risk signals.
        if decision == "allow" and not breakdown:
            continue

        total_penalty = sum(abs(b.get("penalty", 0)) for b in breakdown)
        anomaly_boost = round((s.anomaly_score or 0) * 20) if "anomaly" in active_factors else 0
        confidence = max(0, min(99, 40 + total_penalty + anomaly_boost))

        why_parts = [b["factor"] for b in breakdown] or ["No elevated risk factors"]
        recommended = (
            "Allow — monitor continuously" if decision == "allow"
            else "Require step-up MFA before granting access" if decision == "mfa"
            else "Terminate session and force re-authentication"
        )

        out.append({
            "session_id": s.id,
            "username": u.username,
            "created_at": s.created_at.isoformat() if s.created_at else None,
            "trust_score": score,
            "risk_level": s.risk_level,
            "decision": decision,
            "confidence": confidence,
            "anomaly_score": round(s.anomaly_score or 0, 4),
            "why": " · ".join(why_parts),
            "factors": breakdown,
            "recommended_action": recommended,
            "timeline": timelines.get(u.id, []),
        })

    return out


@router.get("/audit-logs")
def list_audit_logs(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """List audit logs — own for users, workspace members for admins."""
    visible = _visible_user_ids(db, user)
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.user_id.in_(visible))
        .order_by(AuditLog.created_at.desc())
        .limit(200)
        .all()
    )
    return [
        {
            "id":         l.id,
            "user_id":    l.user_id,
            "event_type": l.event_type,
            "severity":   l.severity,
            "message":    l.message,
            "ip_address": l.ip_address,
            "created_at": l.created_at.isoformat() if l.created_at else None,
        }
        for l in logs
    ]


# ── Behavioral biometrics ingest (Phase: continuous validation) ───────────────

from pydantic import BaseModel as _BaseModel
from typing import List as _List, Optional as _Optional


class BiometricsPayload(_BaseModel):
    dwell_times: _Optional[_List[float]] = None
    flight_times: _Optional[_List[float]] = None
    mouse_speeds: _Optional[_List[float]] = None
    click_intervals: _Optional[_List[float]] = None


@router.post("/risk/biometrics")
def ingest_biometrics(
    body: BiometricsPayload,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """
    Receive keystroke/mouse telemetry from the frontend, score it against the
    user's behavioral baseline, and incrementally update that baseline.
    """
    from app.services import biometrics as bio
    from app.models.device import BiometricBaselineRecord

    rec = db.query(BiometricBaselineRecord).filter(
        BiometricBaselineRecord.user_id == user.id).first()
    baseline = bio.BiometricBaseline(
        avg_dwell=rec.avg_dwell if rec else 85.0,
        std_dwell=rec.std_dwell if rec else 25.0,
        avg_flight=rec.avg_flight if rec else 120.0,
        std_flight=rec.std_flight if rec else 40.0,
        avg_mouse_speed=rec.avg_mouse_speed if rec else 0.5,
        std_mouse_speed=rec.std_mouse_speed if rec else 0.2,
        avg_click_interval=rec.avg_click_interval if rec else 1200.0,
        std_click_interval=rec.std_click_interval if rec else 500.0,
        sample_count=rec.sample_count if rec else 0,
    )
    ks = bio.KeystrokeData(dwell_times=body.dwell_times or [], flight_times=body.flight_times or [])
    ms = bio.MouseData(speeds=body.mouse_speeds or [], click_intervals=body.click_intervals or [])

    result = bio.compute_biometric_risk(keystroke=ks, mouse=ms, baseline=baseline)
    updated = bio.update_baseline(baseline, ks, ms)

    if not rec:
        rec = BiometricBaselineRecord(user_id=user.id)
        db.add(rec)
    rec.avg_dwell = updated.avg_dwell; rec.std_dwell = updated.std_dwell
    rec.avg_flight = updated.avg_flight; rec.std_flight = updated.std_flight
    rec.avg_mouse_speed = updated.avg_mouse_speed; rec.std_mouse_speed = updated.std_mouse_speed
    rec.avg_click_interval = updated.avg_click_interval; rec.std_click_interval = updated.std_click_interval
    rec.sample_count = updated.sample_count
    db.commit()

    return result
