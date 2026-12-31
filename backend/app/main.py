# main.py — TrustGuard AI application entry point.
# Run: uvicorn app.main:app --reload
# Docs: http://localhost:8000/docs

import time
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text, inspect as sa_inspect
from sqlalchemy.exc import OperationalError

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.routes import auth, risk, admin
from app.routes import apps as apps_router
from app.routes import oauth as oauth_router
from app.routes import mfa as mfa_router
from app.routes import orgs as orgs_router
from app.routes import webhooks as webhooks_router
from app.routes import compliance as compliance_router
from app.routes import enterprise as enterprise_router
from app.routes import billing_routes as billing_router
from app.routes import billing_webhook as billing_webhook_router
from app.routes import billing_razorpay as billing_razorpay_router
from app.routes import whitelabel_routes as whitelabel_router
from app.routes import webauthn as webauthn_router
from app.routes import superadmin as superadmin_router
from app.routes import mvp as mvp_router
from app.routes import tenant_settings as tenant_settings_router
from app.routes import incidents as incidents_router
from app.routes import threat as threat_router
from app.routes import reports as reports_router
from app.routes import soc as soc_router
from app.routes import geofence as geofence_router
from app.routes import work as work_router
from app.routes import access as access_router
from app.routes import access_rules as access_rules_router
from app.routes import sso as sso_router
from app.routes import scim as scim_router
from app.routes import summary as summary_router
from app.routes import groups as groups_router
from app.routes import public as public_router

# Import models so SQLAlchemy registers all tables
import app.models.oauth_app      # noqa: F401
import app.models.device         # noqa: F401
import app.models.mfa            # noqa: F401
import app.models.organization   # noqa: F401
import app.models.webhook        # noqa: F401
import app.models.branding       # noqa: F401
import app.models.risk_event     # noqa: F401
import app.models.tenant_settings  # noqa: F401
import app.models.group          # noqa: F401
import app.models.platform       # noqa: F401

logger = logging.getLogger("trustguard")


# ── Sentry integration (Phase 5) ─────────────────────────────────────────────
if settings.SENTRY_DSN:
    try:
        import sentry_sdk
        from sentry_sdk.integrations.fastapi import FastApiIntegration
        from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration

        sentry_sdk.init(
            dsn=settings.SENTRY_DSN,
            integrations=[FastApiIntegration(), SqlalchemyIntegration()],
            traces_sample_rate=0.1,   # 10% of requests traced in production
            environment="production" if not settings.DEBUG else "development",
            release=f"trustguard@{settings.APP_VERSION}",
        )
        logger.info("✓ Sentry initialised")
    except ImportError:
        logger.warning("⚠ sentry-sdk not installed — error tracking disabled")


# ── Wait for PostgreSQL to be ready ──────────────────────────────────────────
def _wait_for_db(retries: int = 10, delay: float = 2.0):
    """Retry connecting to Postgres — needed when starting with Docker Compose."""
    for attempt in range(1, retries + 1):
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            logger.info("✓ PostgreSQL connection established")
            return
        except OperationalError as e:
            if attempt == retries:
                raise RuntimeError(f"Cannot connect to PostgreSQL after {retries} attempts: {e}")
            logger.warning(f"  Waiting for PostgreSQL... ({attempt}/{retries})")
            time.sleep(delay)


# ── Run Alembic migrations on startup (production-safe) ──────────────────────
def _run_migrations():
    """
    Apply pending Alembic migrations automatically on startup.
    Falls back to create_all for fresh databases (e.g., local dev without Alembic).
    """
    try:
        from alembic.config import Config
        from alembic import command

        alembic_cfg = Config("alembic.ini")
        command.upgrade(alembic_cfg, "head")
        logger.info("✓ Database migrations applied (Alembic)")
        # Always create_all after migrations: idempotently creates any model
        # table not covered by a migration (e.g. device_profiles, biometric_baselines).
        Base.metadata.create_all(bind=engine)
    except Exception as e:
        logger.warning(f"⚠ Alembic migration failed ({e}), falling back to create_all")
        Base.metadata.create_all(bind=engine)
        logger.info("✓ Database tables created via create_all (fallback)")


# ── Reconcile schema (add columns missing on pre-existing tables) ────────────
def _reconcile_schema():
    """
    Safety net for databases that predate newer columns.

    `create_all` never ALTERs existing tables, and a half-applied Alembic
    history can leave columns missing — both cause 500s on login. This adds any
    missing columns via ADD COLUMN (supported by both SQLite and PostgreSQL).
    """
    # table -> list of (column, logical type)
    # logical types: bool, ts, int, float, str:<n>, text
    expected = {
        "users": [
            ("is_superadmin", "bool"), ("is_quarantined", "bool"),
            ("password_reset_token", "str:256"), ("password_reset_expires", "ts"),
            ("tokens_valid_after", "ts"), ("tos_accepted_at", "ts"), ("tos_accepted_ip", "str:64"),
            ("email_otp_code", "str:128"), ("email_otp_expires", "ts"),
            ("email_verified", "bool"), ("email_verify_token", "str:256"), ("email_verify_expires", "ts"),
        ],
        "active_sessions": [
            ("device", "str:120"), ("country", "str:64"),
            ("anomaly_score", "float"), ("factors_json", "text"),
        ],
        "organizations": [
            ("billing_provider", "str:20"), ("razorpay_customer_id", "str:100"),
            ("razorpay_subscription_id", "str:100"), ("is_suspended", "bool"),
            ("suspended_reason", "str:255"), ("suspended_at", "ts"),
            ("domain", "str:200"), ("domain_verified", "bool"),
        ],
        "risk_events": [
            ("status", "str:16"), ("assignee_id", "int"),
            ("resolution_note", "text"), ("resolved_at", "ts"), ("updated_at", "ts"),
        ],
    }

    def _ddl(logical: str, is_postgres: bool) -> str:
        if logical == "bool":
            return "BOOLEAN DEFAULT " + ("false" if is_postgres else "0")
        if logical == "ts":
            return "TIMESTAMP"
        if logical == "int":
            return "INTEGER"
        if logical == "float":
            return "FLOAT DEFAULT 0"
        if logical == "text":
            return "TEXT"
        if logical.startswith("str:"):
            return f"VARCHAR({logical.split(':')[1]})"
        return "VARCHAR(255)"

    try:
        is_postgres = engine.dialect.name == "postgresql"
        insp = sa_inspect(engine)
        existing_tables = set(insp.get_table_names())
        added = 0
        with engine.begin() as conn:
            for table, cols in expected.items():
                if table not in existing_tables:
                    continue
                have = {c["name"] for c in insp.get_columns(table)}
                for col, logical in cols:
                    if col not in have:
                        conn.execute(text(f'ALTER TABLE {table} ADD COLUMN {col} {_ddl(logical, is_postgres)}'))
                        added += 1
        if added:
            logger.info(f"✓ Schema reconciled — added {added} missing column(s)")
    except Exception as e:
        logger.warning(f"⚠ Schema reconciliation skipped: {e}")


# ── Seed demo data (only when DEMO_SEED=true — never in production) ───────────
def _seed_default_user():
    """Ensure the demo accounts + workspace exist. Skipped unless DEMO_SEED=true."""
    if not settings.DEMO_SEED:
        logger.info("Demo seeding skipped (DEMO_SEED is not true)")
        return
    try:
        from app.services.seed import ensure_demo_data
        ensure_demo_data()
    except Exception as e:
        logger.warning(f"Demo seed skipped: {e}")


# ── Inject secrets from AWS Secrets Manager (Phase 4) ─────────────────────────
try:
    from app.services.secrets_manager import inject_secrets
    inject_secrets()
except Exception as e:
    logger.info(f"Secrets injection skipped: {e}")

# ── Run startup steps ─────────────────────────────────────────────────────────
_wait_for_db()
_run_migrations()
_reconcile_schema()
_seed_default_user()


# ── FastAPI app ───────────────────────────────────────────────────────────────
app = FastAPI(
    title       = settings.APP_NAME,
    version     = settings.APP_VERSION,
    description = "AI-Driven Zero Trust Identity Fabric — continuous identity validation",
    docs_url    = "/docs",
    redoc_url   = "/redoc",
)

# ── CORS ──────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins     = settings.ALLOWED_ORIGINS,
    allow_credentials = True,
    allow_methods     = ["*"],
    allow_headers     = ["*"],
)

# ── Rate Limiter Middleware ───────────────────────────────────────────────────
from app.middleware.rate_limiter import RateLimiterMiddleware
app.add_middleware(RateLimiterMiddleware)

# ── Prometheus Metrics Middleware (Phase 5) ───────────────────────────────────
try:
    from app.middleware.metrics import PrometheusMiddleware
    app.add_middleware(PrometheusMiddleware)
    logger.info("✓ Prometheus metrics enabled")
except ImportError:
    pass  # prometheus-client not installed

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(auth.router,                     prefix="/api/v1")
app.include_router(access_rules_router.router,      prefix="/api/v1")
app.include_router(summary_router.router,           prefix="/api/v1")
app.include_router(scim_router.router,              prefix="/api/v1")
app.include_router(sso_router.router,               prefix="/api/v1")
app.include_router(access_router.router,            prefix="/api/v1")
app.include_router(work_router.router,              prefix="/api/v1")
app.include_router(geofence_router.router,          prefix="/api/v1")
app.include_router(risk.router,                     prefix="/api/v1")
app.include_router(admin.router,                    prefix="/api/v1")
app.include_router(apps_router.router,              prefix="/api/v1")
app.include_router(mfa_router.router,               prefix="/api/v1")
app.include_router(orgs_router.router,              prefix="/api/v1")
app.include_router(webhooks_router.router,           prefix="/api/v1")
app.include_router(compliance_router.router,         prefix="/api/v1")
app.include_router(enterprise_router.router,         prefix="/api/v1")
app.include_router(billing_router.router,            prefix="/api/v1")
app.include_router(billing_webhook_router.router,    prefix="/api/v1")
app.include_router(billing_razorpay_router.router,   prefix="/api/v1")
app.include_router(whitelabel_router.router,         prefix="/api/v1")
app.include_router(webauthn_router.router,           prefix="/api/v1")
app.include_router(superadmin_router.router,         prefix="/api/v1")
app.include_router(mvp_router.router,                prefix="/api/v1")
app.include_router(tenant_settings_router.router,    prefix="/api/v1")
app.include_router(incidents_router.router,          prefix="/api/v1")
app.include_router(threat_router.router,             prefix="/api/v1")
app.include_router(reports_router.router,            prefix="/api/v1")
app.include_router(soc_router.router,                prefix="/api/v1")
app.include_router(groups_router.router,             prefix="/api/v1")
app.include_router(public_router.router,             prefix="/api/v1")
app.include_router(oauth_router.router)              # /oauth/* — external facing


# ── Health ────────────────────────────────────────────────────────────────────
@app.get("/", tags=["Health"])
def root():
    return {"service": settings.APP_NAME, "version": settings.APP_VERSION, "status": "operational"}


@app.get("/health", tags=["Health"])
def health():
    """Health check — also verifies DB is reachable."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        db_status = "ok"
    except Exception:
        db_status = "unreachable"
    return {"status": "ok", "database": db_status}


# ── Prometheus metrics endpoint (Phase 5) ─────────────────────────────────────
@app.get("/metrics", tags=["Monitoring"], include_in_schema=False)
def metrics():
    """Prometheus scrape endpoint."""
    try:
        from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
        from starlette.responses import Response
        return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
    except ImportError:
        return {"error": "prometheus-client not installed"}