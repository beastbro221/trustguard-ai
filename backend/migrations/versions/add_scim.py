"""directory sync tables

Revision ID: add_scim
Revises: add_access_rules
"""
from alembic import op

from app.models.scim import ScimDisabled, ScimToken

revision = "add_scim"
down_revision = "add_access_rules"
branch_labels = None
depends_on = None


def upgrade():
    for model in (ScimToken, ScimDisabled):
        model.__table__.create(op.get_bind(), checkfirst=True)


def downgrade():
    for model in (ScimDisabled, ScimToken):
        model.__table__.drop(op.get_bind(), checkfirst=True)
