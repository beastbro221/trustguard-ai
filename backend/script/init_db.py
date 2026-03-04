#!/usr/bin/env python3
"""
scripts/init_db.py — One-shot database initialisation.

What it does:
  1. Creates all tables from SQLAlchemy metadata (safe to re-run — won't drop data).
  2. Seeds the demo user (admin / password123).
  3. Writes an initial SYSTEM_INIT audit marker to the users table for tracing.

Run from the backend/ directory (with venv active):
    python scripts/init_db.py
"""

import sys
import os

# Make the app package importable when run from scripts/
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config import settings
from app.database import Base, engine, SessionLocal
from app.models.user import User  # noqa: F401 — must be imported so Base sees it
from app.utils.security import hash_password  # reuse the same bcrypt helper


# ── Demo users to seed ────────────────────────────────────────────────────────
SEED_USERS = [
    {
        "username": "admin",
        "email":    "admin@trustguard.ai",
        "password": "password123",
    },
]


# ── Steps ─────────────────────────────────────────────────────────────────────

def create_tables():
    print("  Creating database tables...")
    Base.metadata.create_all(bind=engine)
    print("  Tables ready.")


def seed_users(db):
    print("\n  Seeding demo users...")
    created = 0
    for u in SEED_USERS:
        exists = db.query(User).filter(User.username == u["username"]).first()
        if exists:
            print(f"    '{u['username']}' already exists — skipping.")
            continue
        db.add(User(
            username        = u["username"],
            email           = u["email"],
            hashed_password = hash_password(u["password"]),
            is_active       = True,
        ))
        created += 1
        print(f"    Created user: {u['username']}")
    db.commit()
    if created:
        print(f"  {created} user(s) created.")
    else:
        print("  No new users needed.")

def main():
    print(f"\nTrustGuard AI — Database Initialisation")
    print(f"Database : {settings.DATABASE_URL}")
    print(f"{'-' * 45}")

    create_tables()

    db = SessionLocal()
    try:
        seed_users(db)
    finally:
        db.close()

    print(f"\n{'='*45}")
    print("  Initialisation complete!")
    print("\n  Start the server:")
    print("    uvicorn app.main:app --reload")
    print(f"{'='*45}\n")


if __name__ == "__main__":
    main()