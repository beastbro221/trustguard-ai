# main.py — TrustGuard AI application entry point.
# Run: uvicorn app.main:app --reload
# Docs: http://localhost:8000/docs

import time
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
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
from app.routes import whitelabel_routes as whitelabel_router

# Import models so SQLAlchemy registers all tables
import app.models.oauth_app      # noqa: F401
import app.models.device         # noqa: F401
import app.models.mfa            # noqa: F401
import app.models.organization   # noqa: F401
import app.models.webhook        # noqa: F401

logger = logging.getLogger("trustguard")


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


# ── Create tables ─────────────────────────────────────────────────────────────
def _create_tables():
    Base.metadata.create_all(bind=engine)
    logger.info("✓ Database tables ready")


# ── Seed default user ─────────────────────────────────────────────────────────
def _seed_default_user():
    """Create admin/password123 if no users exist yet."""
    from app.models.user import User
    from app.utils.security import hash_password

    db = SessionLocal()
    try:
        if db.query(User).count() == 0:
            db.add(User(
                username        = "admin",
                email           = "admin@trustguard.ai",
                hashed_password = hash_password("password123"),
                is_active       = True,
            ))
            db.commit()
            logger.info("✓ Seeded default user: admin / password123")
        else:
            logger.info("✓ Users already exist — skipping seed")
    finally:
        db.close()


# ── Run startup steps ─────────────────────────────────────────────────────────
_wait_for_db()
_create_tables()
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

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(auth.router,              prefix="/api/v1")
app.include_router(risk.router,              prefix="/api/v1")
app.include_router(admin.router,             prefix="/api/v1")
app.include_router(apps_router.router,       prefix="/api/v1")
app.include_router(mfa_router.router,        prefix="/api/v1")
app.include_router(orgs_router.router,       prefix="/api/v1")
app.include_router(webhooks_router.router,   prefix="/api/v1")
app.include_router(compliance_router.router, prefix="/api/v1")
app.include_router(enterprise_router.router, prefix="/api/v1")
app.include_router(billing_router.router,    prefix="/api/v1")
app.include_router(whitelabel_router.router, prefix="/api/v1")
app.include_router(oauth_router.router)       # /oauth/* — external facing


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