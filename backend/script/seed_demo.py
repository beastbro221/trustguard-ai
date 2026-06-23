"""Seed (or repair) the TrustGuard demo accounts and workspace.

Run from the backend directory:
    python -m script.seed_demo
    # or
    python script/seed_demo.py

Idempotent: safe to run against an existing database. Creates/repairs the
admin / analyst / employee demo accounts (password123) and the demo workspace.
"""

import sys
import os

# Ensure the backend package is importable when run as a file.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import Base, engine  # noqa: E402
import app.models.user          # noqa: F401,E402
import app.models.organization  # noqa: F401,E402
import app.models.risk_event    # noqa: F401,E402
import app.models.mfa           # noqa: F401,E402
import app.models.device        # noqa: F401,E402
import app.models.webhook       # noqa: F401,E402
import app.models.oauth_app     # noqa: F401,E402
import app.models.branding      # noqa: F401,E402
import app.models.tenant_settings  # noqa: F401,E402


def main():
    # Make sure tables exist (no-op if already created/migrated).
    Base.metadata.create_all(bind=engine)
    from app.services.seed import ensure_demo_data
    result = ensure_demo_data()
    print("Demo seed result:", result)
    print("\nDemo accounts (password: password123):")
    print("  admin     — Admin / Super Admin console")
    print("  analyst   — SOC / Analyst console")
    print("  employee  — Employee self-service portal")


if __name__ == "__main__":
    main()
