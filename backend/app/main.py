# main.py — TrustGuard AI application entry point
# Start: uvicorn app.main:app --reload
# Docs:  http://localhost:8000/docs

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.routes import admin, auth, risk

# ── Create DB tables ──────────────────────────────────────────────────────────
Base.metadata.create_all(bind=engine)

# ── Seed default users ────────────────────────────────────────────────────────
def _seed():
    db = SessionLocal()
    try:
        from app.routes.auth import seed_users
        seed_users(db)
    finally:
        db.close()

_seed()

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

# ── Routers ───────────────────────────────────────────────────────────────────
PREFIX = "/api/v1"
app.include_router(auth.router,  prefix=PREFIX)
app.include_router(risk.router,  prefix=PREFIX)
app.include_router(admin.router, prefix=PREFIX)


# ── Health ────────────────────────────────────────────────────────────────────
@app.get("/", tags=["Health"])
def root():
    return {"service": settings.APP_NAME, "version": settings.APP_VERSION, "status": "operational"}

@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok"}