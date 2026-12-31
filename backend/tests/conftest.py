# Settings must be in place before any test imports the app.
import os
import tempfile

os.environ["DATABASE_URL"] = "sqlite:///" + tempfile.mkdtemp().replace("\\", "/") + "/t.db"
os.environ["SECRET_KEY"] = "test-only-key-0123456789-0123456789"
os.environ["DEBUG"] = "true"
os.environ["DEMO_SEED"] = "true"
os.environ["RESEND_API_KEY"] = ""
os.environ["REQUIRE_EMAIL_VERIFICATION"] = "false"   # tests that need it switch it on
os.environ["STEP_UP_WITHOUT_MFA"] = "true"      # the older tests use emailed codes
os.environ["PASSWORD_MIN_LENGTH"] = "8"

import pytest


@pytest.fixture(autouse=True)
def fixed_business_hours(monkeypatch):
    """Scores must not depend on the time of day the tests happen to run."""
    from app.services import behavioral
    monkeypatch.setattr(behavioral, "is_unusual_time", lambda hour_utc: False)
