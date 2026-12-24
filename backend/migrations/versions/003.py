from app.db import T
from alembic import op

revision = "003"
down_revision = "002"


def upgrade():
    for k in [
        "reservations",
        "delivery",
        "forecast_results",
        "conversations",
        "report_files",
        "disabled_users",
    ]:
        T[k].create(op.get_bind(), checkfirst=True)


def downgrade():
    raise RuntimeError("Restore backup")
