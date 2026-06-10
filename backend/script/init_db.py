#!/usr/bin/env python3
"""
scripts/init_db.py — Create PostgreSQL tables and seed the demo user.

Requires PostgreSQL to be running and DATABASE_URL to be set in .env.

Run from the backend/ directory (venv active):
    python scripts/init_db.py
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.models.user import User  # noqa — registers model with Base
from app.utils.security import hash_password

SEED_USERS = [
    {"username": "admin", "email": "admin@trustguard.ai", "password": "password123"},
]


def wait_for_postgres(retries: int = 15, delay: float = 2.0):
    """Poll until PostgreSQL accepts connections."""
    print(f"  Connecting to: {settings.DATABASE_URL}")
    for attempt in range(1, retries + 1):
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            print("  PostgreSQL is ready.")
            return
        except OperationalError:
            if attempt == retries:
                print(f"\n  ERROR: Could not connect after {retries} attempts.")
                print("  Check that PostgreSQL is running and DATABASE_URL is correct.\n")
                sys.exit(1)
            print(f"  Waiting for PostgreSQL... ({attempt}/{retries})")
            time.sleep(delay)


def create_tables():
    print("\n  Creating tables...")
    Base.metadata.create_all(bind=engine)
    print("  Tables ready.")


def seed(db):
    print("\n  Seeding users...")
    count = 0
    for u in SEED_USERS:
        if db.query(User).filter(User.username == u["username"]).first():
            print(f"    '{u['username']}' already exists — skipped.")
            continue
        db.add(User(
            username        = u["username"],
            email           = u["email"],
            hashed_password = hash_password(u["password"]),
            is_active       = True,
        ))
        count += 1
        print(f"    Created: {u['username']}")
    db.commit()
    print(f"  {count} user(s) added.")


def main():
    print("\nTrustGuard AI — PostgreSQL Initialisation")
    print("=" * 45)

    wait_for_postgres()
    create_tables()

    db = SessionLocal()
    try:
        seed(db)
    finally:
        db.close()

    print("\n  Done! Start the server:")
    print("  uvicorn app.main:app --reload\n")


if __name__ == "__main__":
    main()