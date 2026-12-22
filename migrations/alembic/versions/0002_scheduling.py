"""Add explicit scheduling intervals and pre-vote blind reservations."""
from alembic import op
from atlas.schema_upgrade import apply_native_sql

revision = "0002_scheduling"
down_revision = "0001_native"


def upgrade():
    apply_native_sql(op.get_bind(), ["011_chronological.sql", "070_blind_assignments.sql"])
