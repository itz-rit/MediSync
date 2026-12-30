"""Read-only staging audit. Never print URLs, identifiers or driver errors."""

from pathlib import Path

import sqlalchemy as sa
from dotenv import dotenv_values


def audit():
    settings = dotenv_values(
        Path(__file__).with_name(".env.production"),
        encoding="utf-8-sig",
        interpolate=False,
    )
    url = sa.engine.make_url(settings["DATABASE_URL"])
    if (
        url.query.get("sslmode") != "verify-full"
        or url.get_backend_name() != "postgresql"
    ):
        raise ValueError()
    engine = sa.create_engine(url, connect_args={"connect_timeout": 8})
    with engine.connect() as c:
        c.exec_driver_sql("SET TRANSACTION READ ONLY")
        c.exec_driver_sql("SET LOCAL statement_timeout = '8s'")
        print(
            "TLS",
            c.scalar(sa.text("select ssl from pg_stat_ssl where pid=pg_backend_pid()")),
        )
        print(
            "tables, RLS enabled, browser grants, policies, application RLS",
            c.exec_driver_sql("""
            select count(*), count(*) filter(where relrowsecurity),
            count(*) filter(where has_table_privilege('anon',oid,'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER')
            or has_table_privilege('authenticated',oid,'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER')),
            (select count(*) from pg_policies where schemaname='public'),
            bool_and(relrowsecurity or relname='alembic_version') as application_rls
            from pg_class where relnamespace='public'::regnamespace and relkind in ('r','p')
        """).one(),
        )
        print(
            "outbox",
            c.exec_driver_sql(
                "select status,count(*) from automation_events group by status"
            ).all(),
        )
        print(
            "pending by type, count, attempts, distinct keys",
            c.exec_driver_sql("""
            select e.name,count(*),sum(e.attempts),count(distinct d.dedup)
            from automation_events e left join delivery d on d.event=e.id and d.hospital=e.hospital
            where e.status='Pending' group by e.name
        """).all(),
        )


if __name__ == "__main__":
    try:
        audit()
    except (sa.exc.SQLAlchemyError, ValueError, KeyError, OSError) as error:
        raise SystemExit(type(error).__name__ + " (details withheld)")
