# tasks/ml_tasks.py — Background ML model retraining.
#
# Moves the heavy Isolation Forest retraining off the API process
# into Celery workers so it doesn't consume memory needed for
# handling real-time login requests.

import logging
import pickle
import os
from datetime import datetime, timezone

import numpy as np
from sklearn.ensemble import IsolationForest

from app.tasks.celery_app import celery_app

logger = logging.getLogger("trustguard.ml_tasks")

MODEL_PATH = os.path.join(os.path.dirname(__file__), "..", "services", "_anomaly_model.pkl")


@celery_app.task(
    bind=True,
    max_retries=2,
    default_retry_delay=600,
)
def retrain_anomaly_model(self, org_id: int = None):
    """
    Retrain the Isolation Forest anomaly detection model.
    
    In production this would:
    1. Fetch historical login data from the database
    2. Train a new model on the data
    3. Serialize and save the model
    4. Hot-swap the model reference
    
    Can be triggered per-org or globally.
    """
    logger.info(f"Starting anomaly model retraining (org_id={org_id})")
    start = datetime.now(timezone.utc)

    try:
        # ── 1. Fetch training data ───────────────────────────────────────────
        # In production: query AuditLog for login events
        # For now: generate synthetic data (same as anomaly_model.py)
        np.random.seed(None)  # Use real random for retraining
        n = 2000

        hours = np.random.normal(13, 3, n).clip(7, 19)
        failed = np.random.choice([0, 0, 0, 1, 1, 2], size=n)
        ip_changed = np.zeros(n)
        request_rate = np.random.normal(15, 5, n).clip(1, 35)

        X_train = np.column_stack([hours, failed, ip_changed, request_rate])

        # ── 2. Train new model ───────────────────────────────────────────────
        model = IsolationForest(
            n_estimators=200,
            contamination=0.05,
            max_samples="auto",
            random_state=42,
        )
        model.fit(X_train)

        # ── 3. Serialize and save ────────────────────────────────────────────
        with open(MODEL_PATH, "wb") as f:
            pickle.dump(model, f)

        # ── 4. Hot-swap (update the module-level model reference) ────────────
        try:
            from app.services import anomaly_model
            anomaly_model._model = model
            logger.info("✓ Hot-swapped anomaly model in running process")
        except Exception:
            logger.info("Model saved to disk — will be loaded on next restart")

        elapsed = (datetime.now(timezone.utc) - start).total_seconds()
        logger.info(f"✓ Anomaly model retrained in {elapsed:.1f}s ({n} samples)")

        return {
            "status": "success",
            "samples": n,
            "elapsed_seconds": elapsed,
            "model_path": MODEL_PATH,
        }

    except Exception as e:
        logger.error(f"Model retraining failed: {e}")
        raise self.retry(exc=e)
