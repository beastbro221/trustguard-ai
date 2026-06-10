# database.py — SQLAlchemy engine and session factory for PostgreSQL.
# Connection string is read from DATABASE_URL in .env.
# Format: postgresql://USER:PASSWORD@HOST:PORT/DBNAME

from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

from app.config import settings

_is_sqlite = settings.DATABASE_URL.startswith("sqlite")

if _is_sqlite:
    engine = create_engine(
        settings.DATABASE_URL,
        connect_args={"check_same_thread": False},  # required for SQLite + FastAPI
    )
else:
    engine = create_engine(
        settings.DATABASE_URL,
        pool_pre_ping=True,   # verify connection is alive before each use
        pool_size=10,         # persistent connections in the pool
        max_overflow=20,      # extra connections allowed during burst load
        pool_timeout=30,      # seconds to wait for a free connection
        pool_recycle=1800,    # recycle connections every 30 min (prevents stale conns)
    )

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    """FastAPI dependency — yields a DB session, always closes on exit."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()