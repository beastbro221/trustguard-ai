"""oauth tables match the models; add revoked_tokens

Revision ID: fix_oauth_tables
Revises: fix_mfa_columns
"""
from alembic import op
import sqlalchemy as sa

from app.models.oauth_app import OAuthApp, OAuthCode
from app.models.revoked_token import RevokedToken

revision = "fix_oauth_tables"
down_revision = "fix_mfa_columns"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if inspector.has_table("oauth_apps"):
        columns = {c["name"] for c in inspector.get_columns("oauth_apps")}
        if "client_secret_hash" not in columns:
            # The app could never write to the old layout.
            if inspector.has_table("oauth_codes"):
                op.drop_table("oauth_codes")
            op.drop_table("oauth_apps")
    for model in (OAuthApp, OAuthCode, RevokedToken):
        model.__table__.create(bind, checkfirst=True)


def downgrade():
    pass
