# main.py — TrustGuard AI application entry point
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.routes import admin, auth, risk

# ── Lifespan (Startup/Shutdown) ───────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Handles startup and shutdown events.
    Replaces global module-level execution for better resource management.
    """
    # Startup: Create tables
    Base.metadata.create_all(bind=engine)
    
    # Startup: Seed default users
    db = SessionLocal()
    try:
        from app.routes.auth import seed_users
        seed_users(db)
    finally:
        db.close()
    
    yield  # Application runs here
    
    # Shutdown: Add cleanup logic here if needed (e.g., closing Redis/DB pools)

# ── FastAPI app ───────────────────────────────────────────────────────────────
app = FastAPI(
    title       = settings.APP_NAME,
    version     = settings.APP_VERSION,
    description = "AI-Driven Zero Trust Identity Fabric — continuous identity validation",
    docs_url    = "/docs",
    redoc_url   = "/redoc",
    lifespan    = lifespan,
)

# ── CORS ──────────────────────────────────────────────────────────────────────
# Ensure ALLOWED_ORIGINS in .env is formatted as: '["http://localhost:3000"]'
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
    return {
        "service": settings.APP_NAME, 
        "version": settings.APP_VERSION, 
        "status": "operational"
    }

@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok"}