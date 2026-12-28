from sqlalchemy import Column, DateTime, Integer, String

from app.database import Base


class RevokedToken(Base):
    """A signed-out token. Rows can be deleted once expires_at has passed."""
    __tablename__ = "revoked_tokens"

    id         = Column(Integer, primary_key=True)
    jti        = Column(String(64), unique=True, index=True, nullable=False)
    expires_at = Column(DateTime, nullable=False)
