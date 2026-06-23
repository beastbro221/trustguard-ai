"""Org domain + domain_verified for the tenant creation wizard.

Revision ID: 005_org_domain
Revises: 004_tenant_settings
Create Date: 2026-06-22
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "005_org_domain"
down_revision: Union[str, None] = "004_tenant_settings"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_column(table: str, column: str) -> bool:
    insp = sa.inspect(op.get_bind())
    return column in {c["name"] for c in insp.get_columns(table)}


def upgrade() -> None:
    if not _has_column("organizations", "domain"):
        op.add_column("organizations", sa.Column("domain", sa.String(200), nullable=True))
    if not _has_column("organizations", "domain_verified"):
        op.add_column("organizations", sa.Column("domain_verified", sa.Boolean(), server_default=sa.false()))


def downgrade() -> None:
    for col in ("domain_verified", "domain"):
        if _has_column("organizations", col):
            op.drop_column("organizations", col)
