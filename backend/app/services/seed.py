# services/seed.py — Idempotent demo data seeding.
#
# ensure_demo_data() can run repeatedly and on an EXISTING database: it adds the
# demo accounts (admin/analyst/employee), a demo workspace, and sample telemetry
# only where they are missing — so it works whether the DB is fresh or populated.

import logging
from datetime import datetime, timedelta, timezone

from app.database import SessionLocal
from app.models.user import User, UserRole, ActiveSession, AuditLog
from app.models.organization import Organization, OrgMembership
from app.models.risk_event import RiskEvent
from app.utils.security import hash_password

logger = logging.getLogger("trustguard.seed")

DEMO_PASSWORD = "password123"
DEMO_USERS = [
    ("admin",    "admin@trustguard.ai",    UserRole.admin,   True),   # superadmin
    ("analyst",  "analyst@trustguard.ai",  UserRole.analyst, False),
    ("employee", "employee@trustguard.ai", UserRole.user,    False),
]


def _ensure_user(db, username, email, role, is_superadmin) -> User:
    u = db.query(User).filter(User.username == username).first()
    if u:
        # Repair role/verification so demo accounts always work as intended.
        changed = False
        if u.role != role:
            u.role = role; changed = True
        if not u.email_verified:
            u.email_verified = True; changed = True
        if is_superadmin and not getattr(u, "is_superadmin", False):
            u.is_superadmin = True; changed = True
        if changed:
            logger.info(f"  repaired demo user '{username}'")
        return u
    u = User(username=username, email=email, hashed_password=hash_password(DEMO_PASSWORD),
             role=role, is_active=True, email_verified=True, is_superadmin=is_superadmin,
             last_login=datetime.now(timezone.utc))
    db.add(u)
    db.flush()
    logger.info(f"  created demo user '{username}'")
    return u


def ensure_demo_data() -> dict:
    db = SessionLocal()
    created = {"users": 0, "org": False, "sessions": 0, "events": 0}
    try:
        before = db.query(User).count()
        users = {}
        for username, email, role, su in DEMO_USERS:
            users[username] = _ensure_user(db, username, email, role, su)
        db.flush()
        created["users"] = max(0, db.query(User).count() - before)

        # Demo workspace
        org = db.query(Organization).filter(Organization.slug == "trustguard-demo").first()
        if not org:
            org = Organization(name="TrustGuard Demo", slug="trustguard-demo",
                               domain="trustguard.ai", domain_verified=True,
                               owner_id=users["admin"].id, plan_tier="pro",
                               mau_limit=10_000, api_limit=50_000, subscription_status="active")
            db.add(org); db.flush()
            created["org"] = True

        # Memberships
        roles = {"admin": "owner", "analyst": "admin", "employee": "member"}
        for uname, mrole in roles.items():
            exists = db.query(OrgMembership).filter(
                OrgMembership.org_id == org.id, OrgMembership.user_id == users[uname].id).first()
            if not exists:
                db.add(OrgMembership(user_id=users[uname].id, org_id=org.id, role=mrole))

        now = datetime.now(timezone.utc)

        # Sample sessions (only if the demo users have none yet)
        have_sessions = db.query(ActiveSession).filter(
            ActiveSession.user_id.in_([u.id for u in users.values()])).count()
        if have_sessions == 0:
            samples = [
                (users["admin"],    92, "Low",    "Chrome on Windows", "Local", 0.31),
                (users["analyst"],  68, "Medium", "Firefox on macOS",  "US",    0.55),
                (users["employee"], 41, "High",   "Safari on iOS",     "DE",    0.78),
                (users["employee"], 87, "Low",    "Chrome on Android", "US",    0.22),
            ]
            for i, (u, score, risk, device, country, ascore) in enumerate(samples):
                db.add(ActiveSession(user_id=u.id, trust_score=float(score), risk_level=risk,
                                     ip_address="203.0.113.10", device=device, country=country,
                                     anomaly_score=ascore, is_active=True,
                                     created_at=now - timedelta(hours=i)))
                created["sessions"] += 1

        # Sample incidents (only if none for demo users)
        have_events = db.query(RiskEvent).filter(
            RiskEvent.user_id.in_([u.id for u in users.values()])).count()
        if have_events == 0:
            db.add_all([
                RiskEvent(user_id=users["employee"].id, risk_type="suspicious_login", severity="high",
                          message="Anomalous login at 03:00 UTC from DE", trust_score=41,
                          status="open", timestamp=now - timedelta(hours=2)),
                RiskEvent(user_id=users["employee"].id, risk_type="new_country", severity="medium",
                          message="First login from country: DE", trust_score=41,
                          status="open", timestamp=now - timedelta(hours=2)),
                RiskEvent(user_id=users["analyst"].id, risk_type="new_device", severity="medium",
                          message="First login from device: Firefox on macOS", trust_score=68,
                          status="assigned", assignee_id=users["admin"].id, timestamp=now - timedelta(hours=5)),
            ])
            created["events"] += 3
            for u in users.values():
                db.add(AuditLog(user_id=u.id, event_type="LOGIN", severity="info",
                                message=f"Seed login for {u.username}", ip_address="203.0.113.10"))

        db.commit()
        logger.info(f"✓ Demo data ensured: {created}")
        return created
    except Exception as e:
        db.rollback()
        logger.error(f"Demo seed failed: {e}")
        return {"error": str(e)}
    finally:
        db.close()
