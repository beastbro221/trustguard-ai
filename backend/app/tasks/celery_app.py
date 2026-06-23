# tasks/celery_app.py — Celery application factory.
#
# Uses Redis as the message broker and result backend.
# Workers process webhook dispatching, ML retraining, and email sending.

import os
from celery import Celery

# Read Redis URL from environment (matches config.py)
REDIS_URL = os.environ.get("REDIS_URL", "redis://redis:6379/0")

celery_app = Celery(
    "trustguard",
    broker=REDIS_URL,
    backend=REDIS_URL,
    include=[
        "app.tasks.webhook_tasks",
        "app.tasks.ml_tasks",
        "app.tasks.gdpr_tasks",
    ],
)

# ── Celery configuration ─────────────────────────────────────────────────────
celery_app.conf.update(
    # Serialization
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",

    # Timezone
    timezone="UTC",
    enable_utc=True,

    # Reliability — acknowledge tasks after they complete, not when received
    task_acks_late=True,
    worker_prefetch_multiplier=1,

    # Result expiry — clear results after 1 hour
    result_expires=3600,

    # Task routing
    task_default_queue="default",
    task_routes={
        "app.tasks.webhook_tasks.*": {"queue": "webhooks"},
        "app.tasks.ml_tasks.*":      {"queue": "ml"},
    },

    # Retry policy for broker connection
    broker_connection_retry_on_startup=True,
)

# ── Periodic tasks (Celery Beat) ─────────────────────────────────────────────
celery_app.conf.beat_schedule = {
    "retrain-anomaly-model-daily": {
        "task": "app.tasks.ml_tasks.retrain_anomaly_model",
        "schedule": 86400.0,  # Every 24 hours
        "args": [],
    },
}
