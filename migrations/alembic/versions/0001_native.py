"""Install or adopt the original versioned native relations in place."""
from alembic import op
from atlas.schema_upgrade import apply_native_sql

revision = "0001_native"
down_revision = None


def upgrade():
    apply_native_sql(op.get_bind(), ["001_world.sql", "020_operations.sql", "030_finance.sql",
                     "040_planning.sql", "050_datasets.sql", "060_governance.sql"])
