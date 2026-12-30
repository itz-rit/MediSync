"""Test the public app in its own process, separate from normal demo fixtures."""

import os
import subprocess
import sys


def test_portfolio():
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(
            ("SUPABASE_", "N8N_", "GEMINI_", "DEMO_", "DATABASE_", "APP_ENV")
        )
    }
    env.update(
        APP_ENV="portfolio",
        DEMO_MODE="true",
        FRONTEND_URL="https://ui.invalid",
        GEMINI_ENABLED="false",
        N8N_ENABLED="true",
        N8N_EMAIL_ENABLED="true",
        PYTHON_DOTENV_DISABLED="1",
    )
    subprocess.run([sys.executable, __file__], env=env, check=True, timeout=120)


if __name__ == "__main__":
    from datetime import date, timedelta
    from unittest.mock import patch

    from fastapi.testclient import TestClient

    from app import assistant, db, main, portfolio
    from app.sessions import key

    def visitor(role):
        api = TestClient(
            main.app, base_url="https://api.invalid/api/v1/", client=("192.0.2.7", 443)
        )
        response = api.post("demo", json={"role": role})
        api.headers["Authorization"] = "Bearer " + response.json()["token"]
        return api

    import httpx

    with (
        patch.dict(
            os.environ,
            DEMO_CATALOG_URL="https://demo.supabase.co",
            DEMO_CATALOG_KEY="sb_publishable_fixture",
        ),
        patch("httpx.get") as get,
    ):
        get.return_value = httpx.Response(
            200,
            request=httpx.Request("GET", "https://example.invalid"),
            json=[{"department": 2, "paise": 75000}, {"department": 4, "paise": -1}],
        )
        assert portfolio.prices() == {2: 75000}
        get.side_effect = httpx.ConnectError("offline")
        assert portfolio.prices() == {}
    first, other = visitor("admin"), visitor("admin")
    assert first.get("health").json() == {"status": "ok"}
    assert first.post("demo", json={"role": "unknown"}).status_code == 422
    assert (
        first.options(
            "demo",
            headers={
                "origin": "https://ui.invalid",
                "access-control-request-method": "POST",
            },
        ).status_code
        == 200
    )
    assert (
        first.options(
            "demo",
            headers={
                "origin": "https://other.invalid",
                "access-control-request-method": "POST",
            },
        ).status_code
        == 400
    )
    assert db.env("N8N_ENABLED") == db.env("N8N_EMAIL_ENABLED") == "false"
    assert len(first.get("automation/workflows").json()["previews"]) == 6
    assert first.post("automation/test").json()["result"] == "Simulated"
    assert first.post("automation/mail/claim", json={}).status_code == 403
    day = str(date.fromisoformat(db.now()[:10]) + timedelta(days=2))
    url = "schedule?day=" + day
    original = other.get(url).json()
    result = first.post(
        "patients",
        json={"name": "Synthetic", "phone": "0000099999", "dob": "2000-01-01"},
    )
    pid = result.json()["id"]
    doc = original["doctors"][0]
    slot = first.get("slots", params={"day": day, "doctor": doc["id"]}).json()[0]
    visit = first.post(
        "appointments",
        json={"patient": pid, "doctor": doc["id"], "day": day, "slot": slot},
    )
    assert visit.status_code == 201
    assert first.post(
        "actions/doctor",
        json={
            "name": "Dr Sample",
            "specialty": "Demo",
            "department": doc["department"],
            "fee": "60000",
            "opening": "8",
            "closing": "17",
            "weekdays": "0123456",
            "capacity": "10",
        },
    ).is_success
    updated = first.get(url).json()
    assert len(updated["patients"]) == len(original["patients"]) + 1
    assert len(updated["doctors"]) == len(original["doctors"]) + 1
    assert len(updated["appointments"]) == len(original["appointments"]) + 1
    assert other.get(url).json() == original
    assert visitor("patient").get(url).status_code == 403
    with (
        patch.dict(
            os.environ,
            GEMINI_ENABLED="true",
            GEMINI_API_KEY="test",
            GEMINI_MODEL="test",
        ),
        patch("google.genai.Client") as client,
    ):
        client.side_effect = TimeoutError
        for _ in range(4):
            assert assistant.arrange("summary", {"visits": 3})[1] == "Local fallback"
        assert client.call_count == 3
    assert first.post("logout").is_success
    assert first.get(url).status_code == 401
    digest = key(other.headers["authorization"].split()[1])
    portfolio.sessions[digest]["expires"] = 0
    assert other.get(url).status_code == 401
    assert digest not in portfolio.sessions
