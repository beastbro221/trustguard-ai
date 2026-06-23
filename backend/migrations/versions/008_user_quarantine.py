"""User quarantine flag for SOC isolation.

Revision ID: 008_user_quarantine
Revises: 007_incident_triage
Create Date: 2026-06-22
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "008_user_quarantine"
down_revision: Union[str, None] = "007_incident_triage"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_column(table: str, column: str) -> bool:
    insp = sa.inspect(op.get_bind())
    return column in {c["name"] for c in insp.get_columns(table)}


def upgrade() -> None:
    if not _has_column("users", "is_quarantined"):
        op.add_column("users", sa.Column("is_quarantined", sa.Boolean(), server_default=sa.false()))


def downgrade() -> None:
    if _has_column("users", "is_quarantined"):
        op.drop_column("users", "is_quarantined")
