from alembic import context
from app.db import engine,meta
with engine.begin() as c:
 context.configure(connection=c,target_metadata=meta)
 context.run_migrations()