from sqlalchemy import Column, ForeignKey, Integer, String

from app.database import Base


class AccessRule(Base):
    """"When <condition> then <action>" for one workspace."""
    __tablename__ = "access_rules"

    id        = Column(Integer, primary_key=True)
    org_id    = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    name      = Column(String(80), nullable=False)
    condition = Column(String(20), nullable=False)
    value     = Column(String(40), nullable=False, default="")
    action    = Column(String(12), nullable=False)
