"""conditional access rules

Revision ID: add_access_rules
Revises: encrypt_mfa
"""
from alembic import op

from app.models.access_rule import AccessRule

revision = "add_access_rules"
down_revision = "encrypt_mfa"
branch_labels = None
depends_on = None


def upgrade():
    AccessRule.__table__.create(op.get_bind(), checkfirst=True)


def downgrade():
    AccessRule.__table__.drop(op.get_bind(), checkfirst=True)
