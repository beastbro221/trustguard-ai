"""attendance tables

Revision ID: add_attendance
Revises: add_geofences
"""
from alembic import op

from app.models.work import Shift, WorkRequest

revision = "add_attendance"
down_revision = "add_geofences"
branch_labels = None
depends_on = None


def upgrade():
    for model in (Shift, WorkRequest):
        model.__table__.create(op.get_bind(), checkfirst=True)


def downgrade():
    for model in (WorkRequest, Shift):
        model.__table__.drop(op.get_bind(), checkfirst=True)
