# config.py — Centralised settings loaded from environment / .env file
# All tuneable constants live here. Never hard-code values in routes or services.

from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # ── App ───────────────────────────────────────────────────────────────────
    APP_NAME: str = "TrustGuard AI"
    APP_VERSION: str = "2.0.0"
    DEBUG: bool = True
    ENVIRONMENT: str = "development"

    # ── Database ──────────────────────────────────────────────────────────────
    DATABASE_URL: str = "sqlite:///./trustguard.db"

    # ── Security / JWT ────────────────────────────────────────────────────────
    SECRET_KEY: str = "trustguard-dev-secret-change-in-production-32chars"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # ── Trust Engine ──────────────────────────────────────────────────────────
    INITIAL_TRUST_SCORE: int = 100
    SESSION_KILL_THRESHOLD: int = 30
    ANOMALY_PENALTY: int = 20       # Isolation Forest anomaly detected
    SUSPICIOUS_PENALTY: int = 15    # Simulated suspicious action
    FAILED_LOGIN_PENALTY: int = 10  # Per failed login attempt
    IP_CHANGE_PENALTY: int = 15     # IP address changed mid-session

    # ── CORS ──────────────────────────────────────────────────────────────────
    ALLOWED_ORIGINS: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    """Cached settings — only parsed once per process lifetime."""
    return Settings()


# Convenience alias used throughout the app
settings = get_settings()