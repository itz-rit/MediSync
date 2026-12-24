from alembic import op
from app.db import T
from app.views import queries

revision = "005"
down_revision = "004"


def upgrade():
    if op.get_bind().dialect.name != "postgresql":
        return
    for name in T:
        op.execute(f'ALTER TABLE "{name}" ENABLE ROW LEVEL SECURITY')
        op.execute(f'REVOKE ALL ON "{name}" FROM PUBLIC')
    for role in ["anon", "authenticated"]:
        for name in list(T) + ["vw_" + k for k in queries("postgresql")]:
            op.execute(
                f"""DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='{role}') THEN EXECUTE 'REVOKE ALL ON "{name}" FROM {role}'; END IF; END $$"""
            )


def downgrade():
    raise RuntimeError("Restore backup")
