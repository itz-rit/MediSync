# Staging runbook

Start with [current credential and migration instructions](PORTFOLIO_RELEASE.md).

No resources were created. Obtain approval before provisioning, public exposure, billable work or outbound notifications. The local starter requires neither cloud credentials nor a remote database.

## Verified database transport

Use the approved project's Connect panel for the endpoint and username. Preserve the database and encoded password. Require approval before saving a new DATABASE_URL. Use a DNS hostname for certificate verification and never substitute a raw address.

- Local IPv6 staging should use the direct hostname `db.<project-ref>.supabase.co`, port 5432 and the direct database user. Set `sslmode=verify-full` and `sslrootcert` to the URL-encoded absolute path of the project-root `prod-ca-2021.crt`. Keep the environment file private.
- [Render networking](https://render.com/articles/how-to-connect-a-render-service-to-supabase-postgres) requires IPv4 for this deployment. Prefer direct verified TLS if the project already has IPv4. Otherwise use the dashboard's shared session pooler hostname, project-qualified username and port 5432 only after reviewing the [upstream TLS finding](SECURITY_AND_PRIVACY.md#postgresql-transport-verification). No paid IPv4 add-on is authorized.
- Upload the PEM as a [Render secret file](https://render.com/docs/configure-environment-variables) named `prod-ca-2021.crt`. Set the backend URI query to `sslmode=verify-full&sslrootcert=/etc/secrets/prod-ca-2021.crt`. Never put the connection URI in Vercel.
- From the intended runtime, verify the client TLS state, run `SELECT ssl, version, cipher FROM pg_stat_ssl WHERE pid = pg_backend_pid()` on the same connection and run `python -m alembic current --check-heads`. Expect revision 005. Do not downgrade verification if the CA or hostname check fails.

## Deploy only after authorization

1. Resolve the [security findings](STAGING_VALIDATION.md), review the pending events and obtain release approval. Keep the existing staging project on revision 005. Never run the importer against it again. Confirm backups and the exact target before allowing any migration. For a separate target, request separate provisioning and migration approval.
2. Run the backend tests from backend with `python -m pytest -q`. In frontend run `npm ci --legacy-peer-deps`, `npm test` and `npm run lint`. Use the [environment table](PORTFOLIO_RELEASE.md#4--hosting-after-approval) for the two hosting services. Never upload local environment files. Reserve exact hostnames and ensure both services use the same Supabase project.
3. After repository publication is separately authorized, connect the reviewed commit. Review render.yaml and select the approved plan explicitly before creating anything. For a free rehearsal use a manual Render Web Service on Free with root backend, Python 3.12.13 and build command `pip install -r requirements-production.txt`. On an already verified revision use `uvicorn app.main:app --host 0.0.0.0 --port $PORT --no-access-log`. The blueprint also runs Alembic on startup, so review pending revisions before applying it. Keep the worker absent.
4. Configure the exact Vercel HTTPS origin as FRONTEND_URL. Set the same Site URL in Supabase Auth and allow only approved redirect paths. Keep email login enabled and signup disabled. Confirm API health at /api/v1/health, 401 on an anonymous workspace request and denied CORS for an untrusted origin.
5. On Vercel set the root to frontend and framework to Vite. Set the four public variables, install with `npm ci --legacy-peer-deps`, build with `node check-cloud.mjs && npm run build`, and publish dist only after approval. Check SPA rewrites and run `python backend/scan_release.py frontend/dist` from the repository root on the release build.
6. Test seven sign-ins, role restrictions, session revocation, PDF access and forced reload of a deep link on the approved hosts. Keep the app labeled synthetic. Provider activation and notification delivery require separate approval.

## Estimated monthly cost

A personal non-commercial rehearsal can cost USD 0 within [Render Free](https://render.com/docs/free), [Vercel Hobby](https://vercel.com/pricing) and [Supabase Free](https://supabase.com/pricing) limits. Render Free sleeps after 15 idle minutes. With one [Render web instance](https://render.com/hosting/web-apps) at USD 7, Supabase Pro at USD 25 and one Vercel Pro seat at USD 20, budget USD 52 per month before tax and usage overages. Exclude workers, n8n subscriptions, custom domains, add-ons and paid AI. Verify plan eligibility and current quotes before provisioning.

## Optional services

Keep N8N_ENABLED and GEMINI_ENABLED false until each service is authorized and tested. See N8N_INTEGRATION.md for the event procedure. Set GEMINI_API_KEY and GEMINI_MODEL to a permitted generateContent model and GEMINI_ENABLED=true on the API only. Ask a supported KPI question. Verify the source label and inspect approved request metadata. An unavailable provider returns local ordering. Cloud model files are intentionally disabled. Deploying trained estimators requires separately validated artifacts.

## Rollback

Keep the prior frontend and backend builds and a tested database backup. Pause the worker before a schema rollback. Restore the database snapshot to an isolated instance, check counts and references and reconnect the prior application versions. Reconcile outstanding idempotency keys before enabling delivery.

Reference documentation includes [Supabase password login](https://supabase.com/docs/reference/javascript/auth-signinwithpassword), [private Storage policies](https://supabase.com/docs/guides/storage/security/access-control), [Render Blueprint](https://render.com/docs/blueprint-spec), [Vite on Vercel](https://vercel.com/docs/frameworks/frontend/vite) and [Gemini generateContent](https://ai.google.dev/api/generate-content).
