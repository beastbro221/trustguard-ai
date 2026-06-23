"""Tenant settings — per-org MFA enforcement, risk policy, geo-fencing.

Revision ID: 004_tenant_settings
Revises: 003_mvp_risk_events
Create Date: 2026-06-22
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "004_tenant_settings"
down_revision: Union[str, None] = "003_mvp_risk_events"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_table(table: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(table)


def upgrade() -> None:
    if not _has_table("tenant_settings"):
        op.create_table(
            "tenant_settings",
            sa.Column("id", sa.Integer(), primary_key=True, index=True),
            sa.Column("org_id", sa.Integer(), sa.ForeignKey("organizations.id"), unique=True, nullable=False, index=True),
            sa.Column("require_mfa", sa.Boolean(), server_default=sa.false()),
            sa.Column("mfa_threshold", sa.Integer(), server_default="75"),
            sa.Column("block_threshold", sa.Integer(), server_default="50"),
            sa.Column("geo_mode", sa.String(10), server_default="off"),
            sa.Column("geo_countries", sa.Text(), server_default="[]"),
            sa.Column("updated_at", sa.DateTime(), nullable=True),
        )


def downgrade() -> None:
    if _has_table("tenant_settings"):
        op.drop_table("tenant_settings")
