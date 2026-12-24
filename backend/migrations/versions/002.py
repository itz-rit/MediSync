from alembic import op
from app.db import T

revision = "002"
down_revision = "001"


def upgrade():
    for name in ("credentials", "sessions", "settings", "journals"):
        T[name].create(op.get_bind(), checkfirst=True)


def downgrade():
    raise RuntimeError("Restore backup")
