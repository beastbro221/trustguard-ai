"""Incident triage columns on risk_events.

Revision ID: 007_incident_triage
Revises: 006_session_explainability
Create Date: 2026-06-22
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "007_incident_triage"
down_revision: Union[str, None] = "006_session_explainability"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_column(table: str, column: str) -> bool:
    insp = sa.inspect(op.get_bind())
    return column in {c["name"] for c in insp.get_columns(table)}


def upgrade() -> None:
    if not _has_column("risk_events", "status"):
        op.add_column("risk_events", sa.Column("status", sa.String(16), server_default="open"))
    if not _has_column("risk_events", "assignee_id"):
        op.add_column("risk_events", sa.Column("assignee_id", sa.Integer(), nullable=True))
    if not _has_column("risk_events", "resolution_note"):
        op.add_column("risk_events", sa.Column("resolution_note", sa.Text(), nullable=True))
    if not _has_column("risk_events", "resolved_at"):
        op.add_column("risk_events", sa.Column("resolved_at", sa.DateTime(), nullable=True))
    if not _has_column("risk_events", "updated_at"):
        op.add_column("risk_events", sa.Column("updated_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    for col in ("updated_at", "resolved_at", "resolution_note", "assignee_id", "status"):
        if _has_column("risk_events", col):
            op.drop_column("risk_events", col)
