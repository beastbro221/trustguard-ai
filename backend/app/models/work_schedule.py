from sqlalchemy import Column, ForeignKey, Integer, String

from app.database import Base


class WorkSchedule(Base):
    """Allowed login hours for one employee, in the employee's own region."""
    __tablename__ = "work_schedules"

    id         = Column(Integer, primary_key=True)
    user_id    = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    timezone   = Column(String(64), nullable=False)   # e.g. Asia/Kolkata
    start_time = Column(String(5), nullable=False)    # "09:00"
    end_time   = Column(String(5), nullable=False)    # "18:00"
    set_by     = Column(Integer, ForeignKey("users.id"), nullable=False)
