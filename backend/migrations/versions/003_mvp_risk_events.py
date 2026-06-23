"""MVP additions — risk_events table + session device/country columns.

Revision ID: 003_mvp_risk_events
Revises: 002_zero_trust_fabric
Create Date: 2026-06-22
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "003_mvp_risk_events"
down_revision: Union[str, None] = "002_zero_trust_fabric"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_column(table: str, column: str) -> bool:
    insp = sa.inspect(op.get_bind())
    return column in {c["name"] for c in insp.get_columns(table)}


def _has_table(table: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(table)


def upgrade() -> None:
    if not _has_column("active_sessions", "device"):
        op.add_column("active_sessions", sa.Column("device", sa.String(120), nullable=True))
    if not _has_column("active_sessions", "country"):
        op.add_column("active_sessions", sa.Column("country", sa.String(64), nullable=True))

    if not _has_table("risk_events"):
        op.create_table(
            "risk_events",
            sa.Column("id", sa.Integer(), primary_key=True, index=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False, index=True),
            sa.Column("risk_type", sa.String(40), nullable=False, index=True),
            sa.Column("severity", sa.String(16), server_default="medium"),
            sa.Column("message", sa.Text(), nullable=True),
            sa.Column("trust_score", sa.Integer(), nullable=True),
            sa.Column("timestamp", sa.DateTime(), nullable=True, index=True),
        )


def downgrade() -> None:
    if _has_table("risk_events"):
        op.drop_table("risk_events")
    for col in ("country", "device"):
        if _has_column("active_sessions", col):
            op.drop_column("active_sessions", col)
