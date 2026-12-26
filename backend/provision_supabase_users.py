"""Audit staging by default. Use --apply only after approval for remote changes."""

import argparse
import json
import os
from pathlib import Path
import re
import secrets
import string
import subprocess
from uuid import UUID

from dotenv import dotenv_values
import httpx

ROOT = Path(__file__).resolve().parent
LOGINS = ROOT / ".env.supabase-credentials"
MAPPING = ROOT / ".env.role-map"
ACCOUNTS = {
    "Super Administrator": "super",
    "Hospital Administrator": "admin",
    "Receptionist": "reception",
    "Doctor": "doctor",
    "Nurse": "nurse",
    "Pharmacist": "pharmacy",
    "Patient": "patient",
}
EMAILS = {role: name + "@medisync.example" for role, name in ACCOUNTS.items()}
USERS = "/auth/v1/admin/users"
BUCKETS = "/storage/v1/bucket"
DOCUMENTS = dict(id="documents", name="documents", public=False,
                 file_size_limit=2097152, allowed_mime_types=["application/pdf"])


class Failure(Exception):
    pass


def protected(path):
    def git(*args):
        return subprocess.run(["git", *args, "--", path.name], cwd=ROOT,
                              capture_output=True)

    tracked = git("ls-files")
    if (path.is_symlink() or tracked.returncode or tracked.stdout
            or git("check-ignore", "-q").returncode):
        raise Failure("Git protection or path check failed for " + path.name)


def request(client, method, path, **kwargs):
    response = client.request(method, path, **kwargs)
    if not response.is_success:
        raise Failure(f"{method} {path} returned HTTP {response.status_code}")
    return response.json() if method == "GET" else None


def inventory(client):
    found = {}
    seen = set()
    page = 1
    while True:
        users = request(client, "GET", USERS, params={"page": page, "per_page": 50})["users"]
        for user in users:
            uid = str(UUID(user["id"]))
            if uid in seen:
                raise Failure("Unstable Auth pagination")
            seen.add(uid)
            email = (user.get("email") or "").lower()
            if email in EMAILS.values():
                if email in found:
                    raise Failure("Duplicate target email")
                found[email] = (uid, bool(user.get("email_confirmed_at")))
        if len(users) < 50:
            break
        page += 1
    return found


def bucket(client):
    buckets = request(client, "GET", BUCKETS)
    if not isinstance(buckets, list):
        raise Failure("Unexpected bucket response")
    for item in buckets:
        if item["name"] == "documents":
            if (item.get("public") is not False or
                    any(item.get(k) != v for k, v in DOCUMENTS.items())):
                raise Failure("Existing documents bucket settings differ. Left unchanged.")
            return True
    return False


def provision(client, apply):
    found = inventory(client)
    missing = [role for role, email in EMAILS.items() if email not in found]
    print(f"Auth matched {len(found)}/7. Missing roles:", ", ".join(missing) or "none")
    if "Super Administrator" in missing:
        raise Failure("Expected Super Administrator missing. Check project and email.")
    exists = bucket(client)
    print("Storage documents:", "private, 2 MB, PDF only" if exists else "absent")
    if not apply:
        if len(found) == 7:
            print("Seven unique UUIDs. Confirmed:", sum(v[1] for v in found.values()))
        return

    protected(LOGINS)
    protected(MAPPING)
    previous = dotenv_values(LOGINS, interpolate=False) if LOGINS.exists() else {}
    for role in missing:
        email = EMAILS[role]
        name = ACCOUNTS[role].upper()
        if name + "_PASSWORD" in previous:
            raise Failure("Local credentials already exist for missing role " + role)
        groups = [string.ascii_uppercase, string.ascii_lowercase, string.digits, "!@%+-_"]
        while True:
            password = "".join(secrets.choice("".join(groups)) for _ in range(28))
            if password not in previous.values() and all(set(password) & set(g) for g in groups):
                break
        # Persist before POST so a timeout cannot lose an accepted password.
        with os.fdopen(os.open(LOGINS, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600),
                       "a", encoding="utf-8") as stream:
            stream.write(f"\n{name}_EMAIL={email}\n{name}_PASSWORD={password}\n")
            stream.flush()
            os.fsync(stream.fileno())
        previous[name + "_PASSWORD"] = password
        request(client, "POST", USERS, json=dict(email=email, password=password, email_confirm=True))
        print("Created", role)

    current = inventory(client)
    if len(current) != 7 or any(current[email][0] != old[0] for email, old in found.items()):
        raise Failure("Incomplete accounts or existing UUID changed")
    if any(not current[EMAILS[role]][1] for role in missing):
        raise Failure("New account confirmation incomplete")
    mapping = {role: current[email][0] for role, email in EMAILS.items()}
    line = "SUPABASE_ROLE_MAP='" + json.dumps(mapping, separators=(",", ":")) + "'\n"
    if MAPPING.exists():
        if MAPPING.read_text(encoding="utf-8") != line:
            raise Failure("Existing local role map differs. Left unchanged.")
    else:
        with MAPPING.open("x", encoding="utf-8") as stream:
            stream.write(line)
    if json.loads(dotenv_values(MAPPING)["SUPABASE_ROLE_MAP"]) != mapping:
        raise Failure("Saved role map verification failed")
    print("Verified seven UUID mappings. Confirmed:", sum(v[1] for v in current.values()))
    if not exists:
        request(client, "POST", BUCKETS, json=DOCUMENTS)
    if not bucket(client):
        raise Failure("Bucket verification failed")
    print("Verified private documents bucket, 2 MB, PDF only")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    config = ROOT / ".env.production"
    protected(config)
    env = dotenv_values(config, interpolate=False, encoding="utf-8-sig")
    url = env["SUPABASE_URL"].rstrip("/")
    key = env["SUPABASE_SERVICE_ROLE_KEY"]
    if not key or not re.fullmatch(r"https://[a-z0-9-]+\.supabase\.co", url):
        raise Failure("Check backend Supabase configuration")
    headers = {"apikey": key}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = "Bearer " + key
    with httpx.Client(base_url=url, headers=headers, timeout=20) as client:
        provision(client, args.apply)


if __name__ == "__main__":
    try:
        main()
    except Failure as exc:
        raise SystemExit(str(exc)) from None
    except Exception as exc:
        raise SystemExit(f"Provisioning stopped ({type(exc).__name__}). Audit before retrying.") from None
