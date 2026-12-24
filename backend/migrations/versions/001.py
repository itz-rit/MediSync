from app.db import meta
from alembic import op
revision='001'
down_revision=None
def upgrade():meta.create_all(op.get_bind())
def downgrade():raise RuntimeError('Restore a backup to revert')