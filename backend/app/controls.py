import time, threading, base64, io
from collections import defaultdict, deque
from . import db
from .access import check
from fastapi import Depends
from .access import auth

calls = defaultdict(deque)
lock = threading.Lock()


def limit(key, count, seconds=60):
    with lock:
        times = calls[key]
        while times and times[0] < time.monotonic() - seconds:
            times.popleft()
        check(len(times) < count, "Too many attempts. Try again later.", 429)
        times.append(time.monotonic())


def admin(u=Depends(auth)):
    check(u.role in db.roles[:2], "Administrator access required", 403)
    return u


def pdf(content):
    from pypdf import PdfReader

    try:
        data = base64.b64decode(content, validate=True)
        if (
            len(data) > 2097152
            or not data.startswith(b"%PDF-")
            or not data.rstrip().endswith(b"%%EOF")
        ):
            raise ValueError
        reader = PdfReader(io.BytesIO(data), strict=True)
        if (
            reader.is_encrypted
            or not 1 <= len(reader.pages) <= 100
            or any(
                k in data
                for k in (
                    b"/JavaScript",
                    b"/JS",
                    b"/OpenAction",
                    b"/Launch",
                    b"/EmbeddedFile",
                    b"/AA",
                )
            )
        ):
            raise ValueError
    except Exception:
        check(False, "Upload a plain, unencrypted PDF of at most 100 pages and 2 MB")


def expire(c, h):
    t, b = db.T["reservations"], db.T["beds"]
    cond = (t.c.hospital == h) & (t.c.expires <= db.now())
    c.execute(
        b.update()
        .where(b.c.status == "Reserved", b.c.id.in_(db.s.select(t.c.bed).where(cond)))
        .values(status="Available")
    )
    c.execute(t.delete().where(cond))


def hours(raw):
    try:
        pairs = [part.split("=") for part in raw.split(",") if part.strip()]
        for k, v in pairs:
            start, end = map(int, v.split("-"))
            check(k in list("0123456") and 0 <= start < end <= 24)
        return dict(pairs)
    except ValueError:
        check(False, "Use day=start-end, for example 0=8-14,2=9-16")
