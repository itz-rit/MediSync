from app.db import demo, engine, meta
from seed import seed

if __name__ == "__main__":
    if not demo:
        raise RuntimeError("Enable local demo mode first")
    from alembic import command, config
    from app.sessions import provision

    command.upgrade(config.Config("alembic.ini"), "head")
    with engine.begin() as connection:
        seed(connection)
        provision(connection)
