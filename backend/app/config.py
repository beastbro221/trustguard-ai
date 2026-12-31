# config.py — All settings loaded from .env via pydantic-settings.
#
# Sections: App, Database, Security, Trust Engine, CORS, Stripe,
#           Email (Resend), AWS/S3, Redis, Sentry.

from functools import lru_cache
from pydantic_settings import BaseSettings
from pydantic import field_validator
from typing import Optional, Union


class Settings(BaseSettings):
    # ── Application ───────────────────────────────────────────────────────────
    APP_NAME: str = "TrustGuard AI"
    APP_VERSION: str = "2.0.0"
    DEBUG: bool = False

    # ── Database ──────────────────────────────────────────────────────────────
    DATABASE_URL: str = "postgresql+psycopg://trustguard_user:trustguard_pass@postgres:5432/trustguard_db"

    # ── Security ──────────────────────────────────────────────────────────────
    SECRET_KEY: str = "trustguard-dev-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # ── Trust Engine ──────────────────────────────────────────────────────────
    INITIAL_TRUST_SCORE: int = 100
    PASSWORD_MIN_LENGTH: int = 8
    REQUIRE_EMAIL_VERIFICATION: bool = True
    # Single sign-on. Leave blank to keep it switched off.
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    MICROSOFT_CLIENT_ID: str = ""
    MICROSOFT_CLIENT_SECRET: str = ""
    MICROSOFT_TENANT_ID: str = ""
    SSO_ALLOWED_DOMAINS: str = ""            # e.g. "yourcompany.com"
    SSO_BASE_URL: str = "http://localhost:3000"
    # Ask for an emailed code on risky logins when the user has set up no MFA.
    STEP_UP_WITHOUT_MFA: bool = False
    SESSION_KILL_THRESHOLD: int = 30
    ANOMALY_PENALTY: int = 25
    SUSPICIOUS_PENALTY: int = 15

    # ── CORS ──────────────────────────────────────────────────────────────────
    # Accepts either a JSON list OR a comma-separated string from .env
    ALLOWED_ORIGINS: Union[list[str], str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    @field_validator("ALLOWED_ORIGINS", mode="before")
    @classmethod
    def parse_origins(cls, v):
        if isinstance(v, str):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    # ── Stripe (Phase 1) ─────────────────────────────────────────────────────
    STRIPE_SECRET_KEY: str = ""
    STRIPE_WEBHOOK_SECRET: str = ""
    STRIPE_PRICE_PRO: str = ""          # Stripe Price ID for Pro plan
    STRIPE_PRICE_ENTERPRISE: str = ""   # Stripe Price ID for Enterprise plan
    FRONTEND_URL: str = "http://localhost:3000"

    # ── Razorpay (Phase 5 — multi billing) ───────────────────────────────────
    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: str = ""
    RAZORPAY_WEBHOOK_SECRET: str = ""
    RAZORPAY_PLAN_PRO: str = ""          # Razorpay Plan ID for Pro
    RAZORPAY_PLAN_ENTERPRISE: str = ""   # Razorpay Plan ID for Enterprise

    # ── WebAuthn / FIDO2 (Phase 1) ───────────────────────────────────────────
    WEBAUTHN_RP_ID: str = "localhost"            # relying party id = domain
    WEBAUTHN_RP_NAME: str = "TrustGuard AI"
    WEBAUTHN_ORIGIN: str = "http://localhost:3000"

    # ── Superadmin bootstrap (Phase 3) ───────────────────────────────────────
    SUPERADMIN_EMAIL: str = "superadmin@trustguard.ai"

    # ── Email — Resend (Phase 2) ─────────────────────────────────────────────
    RESEND_API_KEY: str = ""
    EMAIL_FROM: str = "TrustGuard AI <noreply@trustguard.ai>"

    # ── AWS / S3 (Phase 2) ───────────────────────────────────────────────────
    AWS_S3_BUCKET: str = ""
    AWS_ACCESS_KEY_ID: str = ""
    AWS_SECRET_ACCESS_KEY: str = ""
    AWS_REGION: str = "us-east-1"

    # ── Redis (Phase 3 + 4) ──────────────────────────────────────────────────
    REDIS_URL: str = "redis://redis:6379/0"

    # ── Sentry (Phase 5) ─────────────────────────────────────────────────────
    SENTRY_DSN: str = ""

    # ── Secrets Management (Phase 4) ─────────────────────────────────────────
    USE_AWS_SECRETS: bool = False
    AWS_SECRETS_NAME: str = "trustguard/production"

    # ── Demo seeding — NEVER enable in production ─────────────────────────────
    # Set DEMO_SEED=true only in local dev / CI.  Absent or false → no demo accounts.
    DEMO_SEED: bool = False

    # ── Proxy / CDN trust ─────────────────────────────────────────────────────
    # Set TRUST_CF_HEADER=true only when ALL traffic goes through Cloudflare.
    # When false (default), the CF-IPCountry header is ignored.
    TRUST_CF_HEADER: bool = False

    class Config:
        env_file = ".env"
        extra = "ignore"


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

# C7: refuse to start with the well-known default key in non-debug / production.
_DEFAULT_KEY = "trustguard-dev-secret-key-change-in-production"
_key = settings.SECRET_KEY
_WEAK_KEY = _key == _DEFAULT_KEY or _key.upper().startswith("CHANGE") or len(_key) < 32
if not settings.DEBUG and _WEAK_KEY:
    raise RuntimeError(
        "SECRET_KEY is a default, a placeholder or shorter than 32 characters. "
        "Set a strong random key in your .env before running in production."
    )