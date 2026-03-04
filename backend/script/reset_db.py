#!/usr/bin/env python3
"""
scripts/reset_db.py — DROP all tables, recreate, reseed.
⚠ Destroys ALL data. Dev use only.

Run from backend/:  python scripts/reset_db.py
"""

import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import Base, SessionLocal, engine
from app.models.user import User  # noqa


def main():
    if input("Delete all data? Type 'yes': ").strip().lower() != "yes":
        print("Aborted.")
        return
    print("Dropping tables...")
    Base.metadata.drop_all(bind=engine)
    print("Recreating tables...")
    Base.metadata.create_all(bind=engine)
    from script.init_db import seed
    db = SessionLocal()
    try:
        seed(db)
    finally:
        db.close()
    print("Reset complete.")


if __name__ == "__main__":
    main()