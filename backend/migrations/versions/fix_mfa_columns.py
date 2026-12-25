"""mfa_enrollments: match the columns the model uses

Revision ID: fix_mfa_columns
Revises: 009_phase4_completion
"""
from alembic import op
import sqlalchemy as sa

revision = "fix_mfa_columns"
down_revision = "009_phase4_completion"
branch_labels = None
depends_on = None


def upgrade():
    columns = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("mfa_enrollments")}
    if "totp_secret" in columns:
        return
    # The app could never write to the old layout, so the table holds no app data.
    op.drop_table("mfa_enrollments")
    op.create_table(
        "mfa_enrollments",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), unique=True, nullable=False),
        sa.Column("totp_secret", sa.String(64), nullable=False),
        sa.Column("is_verified", sa.Boolean(), default=False),
        sa.Column("enrolled_at", sa.DateTime(), nullable=True),
        sa.Column("last_used", sa.DateTime(), nullable=True),
    )


def downgrade():
    pass
