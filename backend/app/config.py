# config.py — All settings loaded from .env via pydantic-settings.

from functools import lru_cache
from pydantic_settings import BaseSettings
from pydantic import field_validator
from typing import Union


class Settings(BaseSettings):
    APP_NAME: str = "TrustGuard AI"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True

    DATABASE_URL: str = "postgresql+psycopg://trustguard_user:trustguard_pass@postgres:5432/trustguard_db"

    SECRET_KEY: str = "trustguard-dev-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    INITIAL_TRUST_SCORE: int = 100
    SESSION_KILL_THRESHOLD: int = 30
    ANOMALY_PENALTY: int = 25
    SUSPICIOUS_PENALTY: int = 15

    # Accepts either a JSON list OR a comma-separated string from .env
    ALLOWED_ORIGINS: Union[list[str], str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    @field_validator("ALLOWED_ORIGINS", mode="before")
    @classmethod
    def parse_origins(cls, v):
        if isinstance(v, str):
            # Handle comma-separated: "http://a.com,http://b.com"
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    class Config:
        env_file = ".env"


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()