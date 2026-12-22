"""Record scope-bound language transfer permission and verifier qualification without inferring historical consent."""
from alembic import op
from atlas.schema_upgrade import apply_native_sql

revision = "0003_language_consent"
down_revision = "0002_scheduling"


def upgrade():
    apply_native_sql(op.get_bind(), ["080_language_consent.sql"])
