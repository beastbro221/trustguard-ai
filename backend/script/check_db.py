#!/usr/bin/env python3
"""
scripts/check_db.py — Print a summary of the database state.
Run from backend/:  python scripts/check_db.py
"""

import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models.user import User


def main():
    db = SessionLocal()
    try:
        users = db.query(User).all()
        print(f"\nTrustGuard AI — DB Status")
        print("=" * 40)
        print(f"Users: {len(users)}")
        for u in users:
            last = u.last_login.strftime("%Y-%m-%d %H:%M") if u.last_login else "never"
            print(f"  [{u.id:2}] {u.username:15} active={u.is_active}  last_login={last}")
        print()
    finally:
        db.close()


if __name__ == "__main__":
    main()