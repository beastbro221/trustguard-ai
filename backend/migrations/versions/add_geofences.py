"""geo-fencing tables

Revision ID: add_geofences
Revises: add_work_schedules
"""
from alembic import op

from app.models.geofence import Geofence, GeofenceAssignment, GeofenceRequest

revision = "add_geofences"
down_revision = "add_work_schedules"
branch_labels = None
depends_on = None


def upgrade():
    for model in (Geofence, GeofenceAssignment, GeofenceRequest):
        model.__table__.create(op.get_bind(), checkfirst=True)


def downgrade():
    for model in (GeofenceRequest, GeofenceAssignment, Geofence):
        model.__table__.drop(op.get_bind(), checkfirst=True)
