from . import db
import httpx, base64
from .access import check


def storage(path, content=None):
    key = db.env("SUPABASE_SERVICE_ROLE_KEY")
    check(key and path.startswith("documents/"), "Private storage not configured", 503)
    url = db.env("SUPABASE_URL") + "/storage/v1/object/" + path
    headers = {
        "apikey": key,
        "Content-Type": "application/pdf",
    }
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = "Bearer " + key
    try:
        if content is None:
            r = httpx.get(url, headers=headers, timeout=10)
            r.raise_for_status()
            return base64.b64encode(r.content).decode()
        r = httpx.post(
            url, headers=headers, content=base64.b64decode(content), timeout=10
        )
        r.raise_for_status()
        return path
    except httpx.HTTPError:
        check(False, "Private storage unavailable", 503)
