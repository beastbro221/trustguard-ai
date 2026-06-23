# services/secrets_manager.py — Centralized secrets provider.
#
# In development: reads from .env / environment variables.
# In production: fetches from AWS Secrets Manager.
#
# Usage:
#   from app.services.secrets_manager import get_secret
#   db_password = get_secret("DATABASE_URL")

import json
import logging
import os
from functools import lru_cache
from typing import Optional

logger = logging.getLogger("trustguard.secrets")


@lru_cache(maxsize=1)
def _load_aws_secrets(secret_name: str) -> dict:
    """Fetch all secrets from AWS Secrets Manager (cached)."""
    try:
        import boto3

        client = boto3.client(
            "secretsmanager",
            region_name=os.getenv("AWS_REGION", "us-east-1"),
        )
        response = client.get_secret_value(SecretId=secret_name)
        return json.loads(response["SecretString"])
    except Exception as e:
        logger.error(f"Failed to fetch secrets from AWS: {e}")
        return {}


def get_secret(key: str, default: str = "") -> str:
    """
    Get a secret value.
    
    Priority:
    1. Environment variable (always checked first)
    2. AWS Secrets Manager (if USE_AWS_SECRETS=true)
    3. Default value
    """
    # Environment variable takes precedence
    env_value = os.getenv(key)
    if env_value:
        return env_value

    # Try AWS Secrets Manager
    if os.getenv("USE_AWS_SECRETS", "").lower() == "true":
        secret_name = os.getenv("AWS_SECRETS_NAME", "trustguard/production")
        secrets = _load_aws_secrets(secret_name)
        if key in secrets:
            return secrets[key]

    return default


def inject_secrets():
    """
    Load all secrets from AWS and inject them into environment variables.
    Call this early in the application lifecycle (before Settings is loaded).
    """
    if os.getenv("USE_AWS_SECRETS", "").lower() != "true":
        return

    secret_name = os.getenv("AWS_SECRETS_NAME", "trustguard/production")
    secrets = _load_aws_secrets(secret_name)

    for key, value in secrets.items():
        if key not in os.environ:  # Don't override explicit env vars
            os.environ[key] = str(value)
            logger.info(f"Injected secret: {key}")

    logger.info(f"✓ Loaded {len(secrets)} secrets from AWS Secrets Manager")
