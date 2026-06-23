"""Phase 0-4 completion — groups, platform settings, leads, email OTP columns.

Revision ID: 009_phase4_completion
Revises: 008_user_quarantine
Create Date: 2026-06-22
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "009_phase4_completion"
down_revision: Union[str, None] = "008_user_quarantine"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_column(table: str, column: str) -> bool:
    insp = sa.inspect(op.get_bind())
    return column in {c["name"] for c in insp.get_columns(table)}


def _has_table(table: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(table)


def upgrade() -> None:
    # Email OTP columns
    if not _has_column("users", "email_otp_code"):
        op.add_column("users", sa.Column("email_otp_code", sa.String(128), nullable=True))
    if not _has_column("users", "email_otp_expires"):
        op.add_column("users", sa.Column("email_otp_expires", sa.DateTime(timezone=True), nullable=True))

    if not _has_table("groups"):
        op.create_table(
            "groups",
            sa.Column("id", sa.Integer(), primary_key=True, index=True),
            sa.Column("org_id", sa.Integer(), sa.ForeignKey("organizations.id"), nullable=False, index=True),
            sa.Column("name", sa.String(120), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
        )
    if not _has_table("group_memberships"):
        op.create_table(
            "group_memberships",
            sa.Column("id", sa.Integer(), primary_key=True, index=True),
            sa.Column("group_id", sa.Integer(), sa.ForeignKey("groups.id"), nullable=False, index=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False, index=True),
            sa.Column("added_at", sa.DateTime(), nullable=True),
        )
    if not _has_table("platform_settings"):
        op.create_table(
            "platform_settings",
            sa.Column("id", sa.Integer(), primary_key=True, index=True),
            sa.Column("platform_name", sa.String(120), server_default="TrustGuard AI"),
            sa.Column("support_email", sa.String(160), server_default="support@trustguard.ai"),
            sa.Column("allow_signups", sa.Boolean(), server_default=sa.true()),
            sa.Column("default_plan", sa.String(30), server_default="free"),
            sa.Column("maintenance_mode", sa.Boolean(), server_default=sa.false()),
            sa.Column("announcement", sa.Text(), nullable=True),
            sa.Column("updated_at", sa.DateTime(), nullable=True),
        )
    if not _has_table("contact_leads"):
        op.create_table(
            "contact_leads",
            sa.Column("id", sa.Integer(), primary_key=True, index=True),
            sa.Column("name", sa.String(160), nullable=False),
            sa.Column("email", sa.String(160), nullable=False),
            sa.Column("company", sa.String(160), nullable=True),
            sa.Column("message", sa.Text(), nullable=True),
            sa.Column("status", sa.String(20), server_default="new"),
            sa.Column("created_at", sa.DateTime(), nullable=True),
        )


def downgrade() -> None:
    for t in ("contact_leads", "platform_settings", "group_memberships", "groups"):
        if _has_table(t):
            op.drop_table(t)
    for col in ("email_otp_expires", "email_otp_code"):
        if _has_column("users", col):
            op.drop_column("users", col)
