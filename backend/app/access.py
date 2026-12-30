from .db import T, engine, demo, env, roles, s, portfolio
from fastapi import Request, HTTPException
import jwt
import time
from functools import lru_cache
from uuid import UUID


@lru_cache(maxsize=1)
def signing_keys(url):
    return jwt.PyJWKClient(url, timeout=8)


def check(condition, message="Invalid input", code=422):
    if not condition:
        raise HTTPException(code, message)


def active_session(connection, session_id, subject):
    # Supabase removes the session on logout before the signed JWT expires.
    return connection.scalar(
        s.text("SELECT EXISTS (SELECT 1 FROM auth.sessions "
               "WHERE id = :sid AND user_id = :subject)"),
        {"sid": session_id, "subject": subject},
    )


def auth(request: Request):
    token = request.headers.get("authorization", "").removeprefix("Bearer ")
    t = T["profiles"]
    if demo:
        check(
            (portfolio or (request.client.host in ["127.0.0.1", "::1", "testclient"]
            and request.url.hostname in ["localhost", "127.0.0.1", "testserver"]))
            and token,
            "Local demo login required",
            401,
        )
        from .sessions import session_profile

        cond = t.c.id == session_profile(token, engine)
    else:
        try:
            check(
                request.headers.get("authorization", "").startswith("Bearer "),
                "Bearer required",
                401,
            )
            key = signing_keys(env("SUPABASE_JWKS_URL")).get_signing_key_from_jwt(token)
            staging = env("APP_ENV") == "staging"
            claims = jwt.decode(
                token,
                key.key,
                algorithms=["RS256", "ES256"],
                audience="authenticated",
                issuer=env("SUPABASE_URL") + "/auth/v1",
                options={
                    "require": ["exp", "sub", "iat", "role", "session_id"],
                    "verify_iat": not staging,
                },
            )
            # Local clock skew applies only to issuance. Keep exp and nbf strict.
            if staging:
                check(
                    type(claims["iat"]) is int and claims["iat"] <= time.time() + 5,
                    "Invalid issue time", 401,
                )
            check(
                claims["role"] == "authenticated"
                and not claims.get("is_anonymous", False),
                "Invalid profile",
                401,
            )
            sid, subject = UUID(claims["session_id"]), UUID(claims["sub"])
            cond = t.c.subject == str(subject)
        except Exception:
            raise HTTPException(401, "Invalid session")
    with engine.connect() as c:
        if not demo:
            check(active_session(c, sid, subject), "Session ended", 401)
        u = c.execute(t.select().where(cond)).mappings().first()
        check(u and u.role in roles, "Access denied", 403)
        check(
            not c.scalar(
                T["disabled_users"]
                .select()
                .where(T["disabled_users"].c.profile == u.id)
            ),
            "Account disabled",
            403,
        )
    return u


read = [
    "profiles audit_logs hospital_settings",
    "staff suppliers automation_events automation_execution_logs reports",
    "patients invoices payments refunds",
    "consultations prescriptions vital_signs",
    "admissions bed_allocations discharges beds wards",
    "medicines stock_transactions",
    "appointments queue_tokens",
]


def allowed(u):
    i = roles.index(u.role)
    return (
        ("admissions " if i == 6 else "")
        + "departments doctors doctor_leaves notifications "
        + " ".join(
            read[j]
            for j in [
                [0, 1, 2, 3, 4, 5, 6],
                [1, 2, 3, 4, 5, 6],
                [2, 4, 6],
                [2, 3, 5, 6],
                [2, 3, 4, 6],
                [3, 5, 1],
                [2, 3, 6],
            ][i]
        )
    ).split()


def query(k, u):
    check(k in allowed(u), "Access denied", 403)
    t = T[k]
    q = t.select().where(t.c.hospital == u.hospital)
    i = roles.index(u.role)
    a = T["appointments"].c
    if i == 5:
        check(
            k
            in "medicines suppliers prescriptions stock_transactions notifications".split(),
            "Access denied",
            403,
        )
    if i in [3, 4, 6]:
        check(
            k not in ["payments", "refunds"]
            and (i == 6 or k != "invoices")
            and k != "stock_transactions",
            "Access denied",
            403,
        )
        if i == 3:
            check(u.doctor, "Doctor profile required", 403)
            if k == "appointments":
                q = q.where(a.doctor == u.doctor)
            ids = s.select(a.patient).where(
                a.doctor == u.doctor, a.hospital == u.hospital, a.status != "Cancelled"
            )
        if i == 4:
            b = T["admissions"].c
            ids = s.select(b.patient).where(
                b.nurse == u.id, b.released == "", b.hospital == u.hospital
            )
            if k == "admissions":
                q = q.where(b.nurse == u.id)
        if i == 6:
            check(u.patient, "Patient profile required", 403)
            ids = [u.patient]
        if k == "patients":
            q = q.where(t.c.id.in_(ids))
        elif "patient" in t.c and not (i == 3 and k == "appointments"):
            q = q.where(t.c.patient.in_(ids))
        if k == "queue_tokens":
            q = q.where(
                t.c.appointment.in_(query("appointments", u).with_only_columns(a.id))
            )
    if k == "notifications" and i in [2, 5]:
        q = q.where(t.c.patient.is_(None))
    if i == 2 and k == "patients":
        q = q.with_only_columns(
            *(x for x in t.c if x.name not in ["history", "allergies"])
        )
    return q.order_by(t.c.created.desc())


def visible(u):
    result = []
    for k in allowed(u):
        try:
            query(k, u)
            result.append(k)
        except HTTPException:
            pass
    return result


def get(c, k, id, u):
    item = c.execute(query(k, u).where(T[k].c.id == id)).mappings().first()
    check(item, "Record unavailable", 404)
    return item


def slots(c, h, d, day, exclude=""):
    from datetime import date

    try:
        weekday = str(date.fromisoformat(day).weekday())
    except ValueError:
        return []
    l = T["doctor_leaves"].c
    a = T["appointments"].c
    from .operations import options

    prefs = options(c, h, d.id)
    if options(c, h, d.department).get("status") == "Inactive":
        return []
    if weekday not in d.weekdays or c.scalar(
        s.select(l.id).where(l.doctor == d.id, l.day == day)
    ):
        return []
    from .controls import hours

    start, end = map(
        int,
        hours(prefs.get("overrides", ""))
        .get(weekday, f"{d.opening}-{d.closing}")
        .split("-"),
    )
    taken = set(
        c.scalars(
            s.select(a.slot).where(
                a.doctor == d.id,
                a.status != "Cancelled",
                a.id != exclude,
                a.hospital == h,
                a.slot.startswith(day),
            )
        )
    )
    if len(taken) >= int(prefs.get("capacity", 48)):
        return []
    return [
        v
        for i in range(start, end)
        for minute in ["00", "30"]
        if (v := f"{day}T{i:02}:{minute}") not in taken
    ]
