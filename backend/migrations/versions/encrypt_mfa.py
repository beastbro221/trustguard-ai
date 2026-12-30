"""encrypt authenticator secrets

Revision ID: encrypt_mfa
Revises: add_attendance
"""
import sqlalchemy as sa
from alembic import op

from app.models.mfa import MFAEnrollment

revision = "encrypt_mfa"
down_revision = "add_attendance"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    if bind.dialect.name != "sqlite":          # SQLite does not enforce lengths
        op.alter_column("mfa_enrollments", "totp_secret", type_=sa.String(255))
    table = MFAEnrollment.__table__
    for row in bind.execute(sa.select(table.c.id, table.c.totp_secret)).fetchall():
        # Reading decrypts (or passes old plain text through); writing encrypts.
        bind.execute(table.update().where(table.c.id == row.id).values(totp_secret=row.totp_secret))


def downgrade():
    pass
