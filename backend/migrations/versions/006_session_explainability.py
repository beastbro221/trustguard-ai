"""Session explainability columns — anomaly_score + factors_json.

Revision ID: 006_session_explainability
Revises: 005_org_domain
Create Date: 2026-06-22
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "006_session_explainability"
down_revision: Union[str, None] = "005_org_domain"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_column(table: str, column: str) -> bool:
    insp = sa.inspect(op.get_bind())
    return column in {c["name"] for c in insp.get_columns(table)}


def upgrade() -> None:
    if not _has_column("active_sessions", "anomaly_score"):
        op.add_column("active_sessions", sa.Column("anomaly_score", sa.Float(), server_default="0"))
    if not _has_column("active_sessions", "factors_json"):
        op.add_column("active_sessions", sa.Column("factors_json", sa.Text(), nullable=True))


def downgrade() -> None:
    for col in ("factors_json", "anomaly_score"):
        if _has_column("active_sessions", col):
            op.drop_column("active_sessions", col)
