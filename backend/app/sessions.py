import hashlib, secrets, time
from fastapi import APIRouter, Request
from pydantic import BaseModel, Field
from . import db
from .access import check

router = APIRouter(prefix="/api/v1")
accounts = "super admin reception doctor nurse pharmacy patient".split()


def digest(password, salt):
    return hashlib.scrypt(
        password.encode(), salt=salt.encode(), n=131072, r=8, p=1, maxmem=256 * 1024**2
    ).hex()


def provision(c):
    if not db.demo:
        raise RuntimeError("Local only")
    for row in c.execute(db.T["profiles"].select()).mappings():
        login = accounts[db.roles.index(row.role)]
        t = db.T["credentials"]
        if not c.scalar(t.select().where(t.c.profile == row.id)):
            db.insert(
                c,
                row.hospital,
                "credentials",
                profile=row.id,
                login=login,
                digest=digest("Meridian!26-" + login, row.id),
            )


def key(token):
    return hashlib.sha256(token.encode()).hexdigest()


def session_profile(token, engine):
    t = db.T["sessions"].c
    with engine.connect() as c:
        profile = c.scalar(
            db.s.select(t.profile).where(
                t.token == key(token), t.expires > int(time.time())
            )
        )
    check(profile, "Session expired", 401)
    return profile


class Login(BaseModel):
    login: str = Field(max_length=64)
    password: str = Field(max_length=128)


@router.post("/login")
def login(data: Login, request: Request):
    check(
        db.demo
        and request.client.host in ["127.0.0.1", "::1", "testclient"]
        and request.url.hostname in ["localhost", "127.0.0.1", "testserver"],
        "Local only",
        403,
    )
    from .controls import limit

    limit(("login", request.client.host), 35)
    limit(("account", request.client.host, data.login), 10)
    t = db.T["credentials"]
    with db.engine.begin() as c:
        row = c.execute(t.select().where(t.c.login == data.login)).mappings().first()
        hashed = digest(data.password, row.profile if row else "missing")
        check(row and secrets.compare_digest(hashed, row.digest), "Invalid login", 401)
        check(
            not c.scalar(
                db.T["disabled_users"]
                .select()
                .where(db.T["disabled_users"].c.profile == row.profile)
            ),
            "Account disabled",
            403,
        )
        c.execute(
            db.T["sessions"]
            .delete()
            .where(db.T["sessions"].c.expires <= int(time.time()))
        )
        db.insert(
            c,
            row.hospital,
            "audit_logs",
            actor=row.profile,
            action="login",
            record=row.profile,
        )
        token = secrets.token_urlsafe(32)
        db.insert(
            c,
            row.hospital,
            "sessions",
            profile=row.profile,
            token=key(token),
            expires=int(time.time()) + 3600,
        )
        return dict(token=token)


@router.post("/logout")
def logout(request: Request):
    t = db.T["sessions"]
    with db.engine.begin() as c:
        c.execute(
            t.delete().where(
                t.c.token
                == key(request.headers.get("authorization", "").removeprefix("Bearer "))
            )
        )
