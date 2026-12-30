import os, uuid
from datetime import datetime
from zoneinfo import ZoneInfo
from dotenv import load_dotenv
import sqlalchemy as s

load_dotenv()
env = os.getenv
demo = env("DEMO_MODE", "true").lower() == "true"
portfolio = env("APP_ENV") == "portfolio"
if portfolio and not demo:
    raise RuntimeError("Portfolio requires DEMO_MODE=true")
if portfolio:
    from urllib.parse import urlsplit

    origin = urlsplit(env("FRONTEND_URL", ""))
    if (not origin.hostname or origin.username is not None or origin.path
        or origin.query or origin.fragment or "*" in origin.netloc
        or (origin.scheme != "https" and origin.geturl() not in
            {"http://localhost:5173", "http://127.0.0.1:5173"})):
        raise RuntimeError("Set the portfolio frontend origin")
    if env("DATABASE_URL") or env("SUPABASE_SERVICE_ROLE_KEY"):
        raise RuntimeError("Use a separate portfolio environment without staging credentials")
    for flag in ("N8N_ENABLED", "N8N_EMAIL_ENABLED", "N8N_CLOUD_CALLBACKS"):
        os.environ[flag] = "false"
url = "sqlite://" if portfolio else env("DATABASE_URL", "sqlite:///./medisync_demo.db")
if demo and not portfolio and (
    env("APP_ENV", "development") != "development" or not url.startswith("sqlite")
):
    raise RuntimeError("Demo requires local SQLite development")
if not demo and (
    not url.startswith("postgresql")
    or not env("SUPABASE_JWKS_URL")
    or not env("SUPABASE_URL")
):
    raise RuntimeError("Configure Supabase")
if not demo:
    from urllib.parse import urlsplit

    origin = urlsplit(env("FRONTEND_URL", ""))
    if (
        not origin.hostname
        or origin.path
        or origin.username
        or origin.query
        or origin.fragment
        or "*" in origin.netloc
    ):
        raise RuntimeError("Set one exact frontend origin without a trailing slash")
    if (
        env("SUPABASE_JWKS_URL")
        != env("SUPABASE_URL") + "/auth/v1/.well-known/jwks.json"
    ):
        raise RuntimeError("JWKS must match the configured Supabase project")
    if env("APP_ENV") in ("production", "staging") and s.engine.make_url(url).query.get(
        "sslmode"
    ) not in ("require", "verify-ca", "verify-full"):
        raise RuntimeError("Hosted PostgreSQL requires TLS")
    local_staging = env("APP_ENV") == "staging" and env("FRONTEND_URL") in (
        "http://localhost:5173", "http://127.0.0.1:5173"
    )
    if not all(
        env(k, "").startswith("https://")
        for k in ["FRONTEND_URL", "SUPABASE_URL", "SUPABASE_JWKS_URL"]
        if k != "FRONTEND_URL" or not local_staging
    ):
        raise RuntimeError("Require HTTPS origins")
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
engine = s.create_engine(url, hide_parameters=True)
if engine.dialect.name == "sqlite":

    @s.event.listens_for(engine, "connect")
    def config(db, _):
        db.execute("pragma foreign_keys=ON")
        db.execute("pragma busy_timeout=15000")


def now():
    return (
        datetime.now(ZoneInfo(env("HOSPITAL_TIMEZONE", "Asia/Kolkata")))
        .replace(tzinfo=None, microsecond=0)
        .isoformat()
    )


def uid():
    return str(uuid.uuid4())


meta = s.MetaData()
schema = """hospitals name
profiles name subject role doctor:doctors? patient:patients?
roles name
user_roles profile:profiles role_id:roles
departments name
doctors name department:departments specialty fee# opening# closing# weekdays
doctor_availability doctor:doctors day opening# closing#
doctor_leaves doctor:doctors day
staff name job department:departments
patients name dob gender blood phone email address emergency history allergies archived#
patient_documents patient:patients name content
appointments patient:patients doctor:doctors slot status
appointment_status_history appointment:appointments status
queue_tokens appointment:appointments number# priority# status start end
consultations patient:patients doctor:doctors notes observations
vital_signs patient:patients readings
prescriptions patient:patients doctor:doctors medicine:medicines dosage frequency duration instructions status
prescription_items prescription:prescriptions medicine:medicines instructions
wards name
beds name ward:wards status
admissions patient:patients bed:beds nurse:profiles? released
bed_allocations admission:admissions bed:beds
discharges admission:admissions notes
medicines name generic category manufacturer supplier:suppliers batch unit cost# price# quantity# threshold# expiry
medicine_batches medicine:medicines batch expiry
suppliers name phone
stock_transactions medicine:medicines delta# reason
purchase_orders supplier:suppliers status
purchase_order_items purchase:purchase_orders medicine:medicines quantity#
invoices patient:patients department:departments service amount# discount# paid# status
invoice_items invoice:invoices service amount#
payments invoice:invoices amount# method
refunds invoice:invoices amount# method
notifications patient:patients? message
automation_workflows name
automation_events name payload status attempts# due
automation_execution_logs event:automation_events status
ml_models name metrics
ml_predictions name prediction
reports name parameters
audit_logs actor action record
hospital_settings name value
credentials profile:profiles login digest
sessions profile:profiles token expires#
settings target data
journals target kind data
reservations patient:patients bed:beds expires
delivery event:automation_events dedup state
forecast_results kind category period actual predicted
conversations actor topic source
report_files report:reports format content
disabled_users profile:profiles"""
T = meta.tables
for line in schema.splitlines():
    name, *fields = line.split()
    cols = [
        s.Column("id", s.String(36), primary_key=True, default=uid),
        s.Column("created", s.Text, default=now, nullable=False),
        s.Column("updated", s.Text, default=now, onupdate=now, nullable=False),
    ]
    if name != "hospitals":
        cols.append(
            s.Column(
                "hospital", s.ForeignKey("hospitals.id"), nullable=False, index=True
            )
        )
    for f in fields:
        key, _, ref = f.rstrip("?#").partition(":")
        cols.append(
            s.Column(
                key,
                s.ForeignKey(ref + ".id")
                if ref
                else s.BigInteger
                if "#" in f
                else s.Text,
                nullable="?" in f,
                index=bool(ref),
            )
        )
    s.Table(name, meta, *cols)


def unique(table, *keys, where=s.true()):
    t = T[table]
    s.Index(
        "uq_" + table + "_" + keys[0],
        t.c.hospital,
        *[t.c[k] for k in keys],
        unique=True,
        sqlite_where=where,
        postgresql_where=where,
    )


s.Index("identity_subject", T["profiles"].c.subject, unique=True)
for k, f in [("credentials", "login"), ("sessions", "token"), ("settings", "target")]:
    unique(k, f)
for k in ("doctor", "patient"):
    unique("appointments", k, "slot", where=T["appointments"].c.status != "Cancelled")
for k in ("bed", "patient"):
    unique("admissions", k, where=T["admissions"].c.released == "")
unique("reservations", "bed")
unique("reservations", "patient")
unique("delivery", "dedup")
unique("disabled_users", "profile")
unique("queue_tokens", "appointment")
unique("queue_tokens", "number")
for table, cond in [
    ("medicines", "quantity>=0 AND price>=0"),
    ("invoices", "paid>=0 AND paid<=amount AND amount>=0"),
    ("doctors", "opening>=0 AND closing<=24 AND closing>opening"),
]:
    T[table].append_constraint(s.CheckConstraint(cond))
roles = [
    "Super Administrator",
    "Hospital Administrator",
    "Receptionist",
    "Doctor",
    "Nurse",
    "Pharmacist",
    "Patient",
]


def insert(c, h, key, **data):
    row = dict(id=uid(), hospital=h, **data)
    c.execute(T[key].insert(), row)
    return row["id"]
