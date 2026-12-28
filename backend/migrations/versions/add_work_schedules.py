"""per-employee work schedules

Revision ID: add_work_schedules
Revises: fix_oauth_tables
"""
from alembic import op

from app.models.work_schedule import WorkSchedule

revision = "add_work_schedules"
down_revision = "fix_oauth_tables"
branch_labels = None
depends_on = None


def upgrade():
    WorkSchedule.__table__.create(op.get_bind(), checkfirst=True)


def downgrade():
    WorkSchedule.__table__.drop(op.get_bind(), checkfirst=True)
