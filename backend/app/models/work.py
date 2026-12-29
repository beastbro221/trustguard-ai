from sqlalchemy import Column, DateTime, ForeignKey, Integer, String

from app.database import Base


class Shift(Base):
    """One clock-in to clock-out. Times are UTC."""
    __tablename__ = "shifts"

    id            = Column(Integer, primary_key=True)
    user_id       = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    started_at    = Column(DateTime, nullable=False)
    ended_at      = Column(DateTime)
    break_started = Column(DateTime)
    break_seconds = Column(Integer, nullable=False, default=0)


class WorkRequest(Base):
    """Time off, or a correction to recorded time, awaiting approval."""
    __tablename__ = "work_requests"

    id         = Column(Integer, primary_key=True)
    user_id    = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    kind       = Column(String(12), nullable=False)        # leave | correction
    day_from   = Column(String(10), nullable=False)
    day_to     = Column(String(10), nullable=False)
    note       = Column(String(300), nullable=False)
    status     = Column(String(10), nullable=False, default="pending")
    decided_by = Column(Integer, ForeignKey("users.id"))
