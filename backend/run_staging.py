"""Run only the local API with the configured staging project."""

import os
from pathlib import Path

import uvicorn
from dotenv import dotenv_values

if __name__ == "__main__":
    settings = dotenv_values(
        Path(__file__).with_name(".env.production"),
        encoding="utf-8-sig",
        interpolate=False,
    )
    for key in (
        "DATABASE_URL",
        "SUPABASE_URL",
        "SUPABASE_JWKS_URL",
        "SUPABASE_SERVICE_ROLE_KEY",
    ):
        if not settings.get(key):
            raise SystemExit(f"Missing staging setting {key}")
        os.environ[key] = settings[key]
    gemini = settings.get("GEMINI_ENABLED", "false").lower() == "true"
    if gemini:
        for key in ("GEMINI_API_KEY", "GEMINI_MODEL"):
            if not settings.get(key):
                raise SystemExit(f"Missing staging setting {key}")
            os.environ[key] = settings[key]
    callback = settings.get("N8N_CALLBACK_SECRET") or ""
    if callback and callback == settings.get("N8N_WEBHOOK_SECRET"):
        raise SystemExit("Use separate inbound and callback credentials")
    os.environ.update(
        APP_ENV="staging",
        DEMO_MODE="false",
        FRONTEND_URL="http://localhost:5173",
        GEMINI_ENABLED=str(gemini).lower(),
        N8N_ENABLED="false",
        N8N_CALLBACK_SECRET=callback,
        N8N_EMAIL_ENABLED="false",
    )
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, access_log=False)
