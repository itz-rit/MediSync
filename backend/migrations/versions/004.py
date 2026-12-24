from alembic import op
from app.views import queries

revision = "004"
down_revision = "003"


def upgrade():
    for name, sql in queries(op.get_bind().dialect.name).items():
        op.execute("CREATE VIEW vw_" + name + " AS " + sql)


def downgrade():
    for name in queries(op.get_bind().dialect.name):
        op.execute("DROP VIEW vw_" + name)
