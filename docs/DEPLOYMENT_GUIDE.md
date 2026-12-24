# Staging runbook

Start with [current credential and migration instructions](PORTFOLIO_RELEASE.md).

No resources were created. Obtain approval before provisioning, public exposure, billable work or outbound notifications. The local starter requires neither cloud credentials nor a remote database.

## Prepare PostgreSQL and Supabase

1. Use a separate staging project. Back up before migrations. Use an owner connection with TLS through DATABASE_URL using postgresql+psycopg:// and sslmode=require. Set APP_ENV=staging, DEMO_MODE=false, FRONTEND_URL to the exact HTTPS frontend origin, SUPABASE_URL to the project URL and SUPABASE_JWKS_URL to the Auth JWKS endpoint ending /auth/v1/.well-known/jwks.json. Configure asymmetric RS256 or ES256 signing. Set SUPABASE_SERVICE_ROLE_KEY on the backend only.
2. Install requirements-production.txt dependencies and run `python -m alembic upgrade head` in backend. Review all ten views, revoked direct client grants and RLS. The API connection must be authorized to access the tables. Validate role and tenant checks using two isolated tenants. PostgreSQL DDL compilation was checked locally. Execution on a live PostgreSQL server remains unverified.
3. Optional staging seed only. Inspect the local database and confirm it contains strictly synthetic records. First provision seven Auth users and set SUPABASE_ROLE_MAP with their distinct UUIDs. Set IMPORT_SYNTHETIC=yes and run `python copy_synthetic.py` from backend against an empty staging database, then remove both import settings. The importer copies application rows and preserves related identifiers. It excludes sessions and credentials and stops on documents or unfinished outbox events. It is not a production data migration utility.
4. Create a private bucket called documents. Deny public reads and direct client writes. Verify the imported Auth UUIDs in profiles.subject and check patient and doctor links. Test with an unprivileged account before granting further access.

## API and frontend

Review render.yaml before applying it. Set the production environment only after staging. The web service runs Alembic before Uvicorn. Run a single separate worker from backend with python worker.py and the same database settings if scheduled outbox processing is required. The worker is not provisioned by the template. Configure liveness at /api/v1/health. Test failed startup for invalid settings and verify restoration procedures.

Use frontend as the Vercel root. Set VITE_DEMO_MODE=false, VITE_API_BASE_URL to the HTTPS API ending /api/v1, VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY to the public project settings. Build with npm ci --legacy-peer-deps followed by npm run build. Confirm CORS, token expiry and profile restrictions. The frontend signs in by email and password and requires sign-in again after expiry. It does not automatically refresh sessions.

## Optional services

Keep N8N_ENABLED and GEMINI_ENABLED false until each service is authorized and tested. See N8N_INTEGRATION.md for the event procedure. Set GEMINI_API_KEY and GEMINI_MODEL to a permitted generateContent model and GEMINI_ENABLED=true on the API only. Ask a supported KPI question. Verify the source label and inspect approved request metadata. An unavailable provider returns local ordering. Cloud model files are intentionally disabled. Deploying trained estimators requires separately validated artifacts.

## Rollback

Keep the prior frontend and backend builds and a tested database backup. Pause the worker before a schema rollback. Restore the database snapshot to an isolated instance, check counts and references and reconnect the prior application versions. Reconcile outstanding idempotency keys before enabling delivery.

Reference documentation includes [Supabase password login](https://supabase.com/docs/reference/javascript/auth-signinwithpassword), [private Storage policies](https://supabase.com/docs/guides/storage/security/access-control), [Render Blueprint](https://render.com/docs/blueprint-spec), [Vite on Vercel](https://vercel.com/docs/frameworks/frontend/vite) and [Gemini generateContent](https://ai.google.dev/api/generate-content).
