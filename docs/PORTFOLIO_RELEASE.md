# Portfolio release checklist

This is a staging plan. No public services have been deployed. Keep the workspace on loopback until the project owner approves a hosted release. Use only synthetic data and separate staging credentials. Never paste keys in tickets, source files or frontend settings.

## Staging handoff

The approved synthetic import is complete. Do not repeat it. Revision 005 has 52 application tables, 12 views, 99 validated foreign keys and an initial 18,097 records. The extra public table tracks Alembic. All seven profiles match confirmed Auth identities. Local credentials and sessions stayed out of PostgreSQL.

- Follow the [loopback instructions](../README.md#local-supabase-staging). Staging allows five seconds of clock skew on token issuance only.
- Run `python provision_supabase_users.py` from backend for a read-only inventory. Keep `.env.supabase-credentials` and `.env.role-map` private and off both hosting platforms.
- All seven browser logins passed. See the [staging rehearsal](STAGING_VALIDATION.md). Review the pooler connection before release. The client negotiated TLS but the upstream session reported SSL off in pg_stat_ssl.
- The original import had no consultations or prescriptions. The live rehearsal added one of each. Leave the workflow worker off pending outbox review. A private synthetic PDF remains under documents/staging-check/ for access checks.

## 1 · Supabase

1. Open the approved staging project in the [Supabase dashboard](https://supabase.com/dashboard). Choose **Connect → Session pooler** for a backend with IPv4 connectivity or use Direct connection with IPv6. Copy the URI, URL-encode the database password in its placeholder and append ?sslmode=require (or use verified TLS with an appropriate CA). If the password is lost, use the project's **Database → Settings** reset control only after coordinating with existing users. Save as DATABASE_URL. The application selects psycopg. Avoid transaction pooling for this rehearsal.
2. In **Connect** copy Project URL without the trailing slash as SUPABASE_URL and VITE_SUPABASE_URL. Set SUPABASE_JWKS_URL to that origin followed by /auth/v1/.well-known/jwks.json. In **Project Settings → JWT Keys** confirm that the active signing key is asymmetric ES256 or RS256. Do not change a shared project's signing keys for a demo.
3. In **Project Settings → API Keys** copy the publishable key to VITE_SUPABASE_ANON_KEY. Create a backend-only secret key and put it in SUPABASE_SERVICE_ROLE_KEY. The adapter also accepts a legacy service_role key. Never give the service credential to the browser. See [key types](https://supabase.com/docs/guides/getting-started/api-keys) and [database connections](https://supabase.com/docs/guides/database/connecting-to-postgres).
4. Go to **Authentication → Providers → Email** and enable email/password. Disable open registration for the demo. Under **Authentication → URL Configuration** enter the exact authorized frontend URL as Site URL. Allow only explicitly approved redirect URLs. This client uses password login, so there is no OAuth callback route. Email confirmation and recovery must be tested separately if enabled.
5. In **Authentication → Users → Add user → Create new user**, provision seven distinct accounts with unique passwords. Use confirmed test accounts. Copy each User UID. Do not reuse the local demo passwords. Place the following one-line JSON in SUPABASE_ROLE_MAP on the migration machine only. Replace every placeholder with the corresponding Auth UUID.

```json
{"Super Administrator":"UUID1","Hospital Administrator":"UUID2","Receptionist":"UUID3","Doctor":"UUID4","Nurse":"UUID5","Pharmacist":"UUID6","Patient":"UUID7"}
```

6. In **Storage → Buckets → New bucket**, create documents with Public disabled, maximum file size 2 MB and MIME type application/pdf. Check **Storage → Policies** for broad existing rules and deny direct public client access. The backend checks authorization before reading or writing. Confirm an unauthenticated request cannot read a test object. See [Storage access control](https://supabase.com/docs/guides/storage/security/access-control).
7. Use a dedicated empty target and an owner connection for migrations. Review the source before exporting. Start from backend with the local Python environment and the database, HTTPS origin and auth variables above set in the process environment. Set APP_ENV=staging, DEMO_MODE=false, IMPORT_SYNTHETIC=yes and SUPABASE_ROLE_MAP just for the import. Keep N8N_ENABLED=false and GEMINI_ENABLED=false.

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe copy_synthetic.py
Remove-Item Env:IMPORT_SYNTHETIC, Env:SUPABASE_ROLE_MAP
```

The import uses a read-only SQLite snapshot. It checks foreign keys, requires one profile per role, refuses pending outbox work and document-bearing datasets and checks every imported count before commit. Local credentials and sessions are excluded. Profile IDs and linked doctor and patient IDs remain intact. Never import real patient records through this script. Keep the workflow worker stopped until reviewed. PostgreSQL RLS is enabled on application tables with direct client grants revoked. FastAPI uses privileged access and still owns authorization. Validate against the hosted roles directly, including policies on storage.objects.

8. In **SQL Editor** check the migration revision and confirm seven one-to-one matches. Avoid returning subject IDs in a public demo.

```sql
select version_num from alembic_version;
select p.role, count(*) as profiles, count(u.id) as mapped
from public.profiles p left join auth.users u on p.subject=u.id::text
group by p.role order by p.role;
select count(*) from public.appointments;
select count(*) from public.patients;
```

Verify unauthenticated workspace requests return 401, a patient cannot access /system, and each profile sees only its permitted records. Never grant direct browser access to resolve a failed API request.

## Release gates

- Staging browser grants on public.alembic_version were revoked and [verified](STAGING_VALIDATION.md#migration-metadata-permissions-verified-on-26-december-2026). After restoring or recreating the table, recheck effective browser privileges, PUBLIC and inherited grants, and run `python -m alembic current --check-heads` with the migration role.
- Review the upstream pooler session reporting SSL off. Obtain the project CA from Database Settings before testing direct verify-full. Require approval for connection changes.
- Keep both provider flags false. Never run the synthetic importer again against this database. The [deployment procedure](DEPLOYMENT_GUIDE.md) covers the two hosted origins, validation and cost assumptions.

## 2 · Gemini

Use the [API keys page](https://aistudio.google.com/apikey). Choose an authorized project without paid billing, confirm the free tier and choose Create API key. Restrict the key to the Gemini API. Save it only in the ignored backend environment as GEMINI_API_KEY. Set GEMINI_MODEL=gemini-3.5-flash-lite after confirming availability for the key. Check [structured output support](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite) and [current free quotas and data terms](https://ai.google.dev/gemini-api/docs/pricing). Never enable billing for this check.

Set GEMINI_ENABLED=true only after approval. The [Google Gen AI SDK](https://ai.google.dev/gemini-api/docs/libraries) receives a fixed topic and aggregate numbers. It can prioritize known KPI keys only. The server renders figures and precomputed notes. It does not ask the model to perform SQL, offer medical advice or write unverified conclusions.

Test Visits today and match the figures against Business intelligence for the same dates. Gemini ordering indicates a validated provider response. Local fallback indicates a failed or unusable response. Confirm the provider's quota and data-use policy before testing. Turn the flag off to return to deterministic mode.

## 3 · n8n

Open your existing workflow in n8n and use the editor menu → Download to export a sanitized copy for mapping review. Remove example patient data and pinned outputs. No export was available here. In a test copy, select each Webhook node → Parameters → POST → Authentication → Header Auth. Create a credential named X-MediSync-Secret with a random value of at least 32 characters. Use that same value as N8N_WEBHOOK_SECRET. Select the Production URL after reviewing the branch, then publish or activate only with permission. Copy the three endpoint URLs into N8N_APPOINTMENT_WEBHOOK_URL, N8N_NOTIFICATION_WEBHOOK_URL and N8N_DAILY_REPORT_WEBHOOK_URL. Set N8N_ENABLED=true on the API and worker together only in the controlled test. The [integration guide](N8N_INTEGRATION.md) defines the full payload contract.

Route appointment.confirmed, appointment.cancelled and appointment.reminder to the existing mail logic and the authorized administrator branch. Do not send a second confirmation on appointment.created. Use inventory.low_stock for stock alerts, report.daily for the scheduled report and connection.test for a non-sending health branch. Use the event ID as a durable deduplication key. Per-event references require a separately authorized recipient mapping. A 2xx response proves webhook acknowledgment only. Verify the actual test recipient and workflow execution log separately. If the workflow already sends a daily email, disable its duplicate schedule in the test copy before enabling MediSync scheduling.

## 4 · Hosting after approval

Replace bracketed values only in the hosting dashboards. Leave optional webhook settings and provider keys unset.

| Service | Variable | Value |
| --- | --- | --- |
| Render | PYTHON_VERSION | 3.12.13 |
| Render | APP_ENV | production |
| Render | DEMO_MODE | false |
| Render | FRONTEND_URL | `https://<approved-vercel-host>` |
| Render | DATABASE_URL | Approved PostgreSQL session URI with TLS from the backend secret store |
| Render | SUPABASE_URL | `https://<project-ref>.supabase.co` |
| Render | SUPABASE_JWKS_URL | `https://<project-ref>.supabase.co/auth/v1/.well-known/jwks.json` |
| Render | SUPABASE_SERVICE_ROLE_KEY | Backend secret from the approved project |
| Render | GEMINI_ENABLED | false |
| Render | N8N_ENABLED | false |
| Vercel | VITE_DEMO_MODE | false |
| Vercel | VITE_API_BASE_URL | `https://<approved-render-host>/api/v1` |
| Vercel | VITE_SUPABASE_URL | Same project origin as Render |
| Vercel | VITE_SUPABASE_ANON_KEY | Public publishable key from that project |

The Render start command runs Alembic. Confirm the target and approve pending migrations before rollout. Keep staging credentials separate from production.

- In Render use **New → Blueprint** to review render.yaml or **New → Web Service** with root backend. Set Python 3.12.13, build with pip install -r requirements-production.txt and start with python -m alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT --no-access-log. Health path is /api/v1/health. Set backend/.env.production.example values under Environment. Use APP_ENV=production, DEMO_MODE=false, DATABASE_URL with TLS, FRONTEND_URL as a single HTTPS origin with no trailing slash, and the four Supabase variables. Do not upload a SQLite database. Confirm the health endpoint before publishing the UI.
- Scheduled work requires exactly one long-running separate worker with the same server settings and command python worker.py. It is deliberately absent from the web blueprint. Do not create a billable worker without approval. The worker and API must agree on enable flags.
- In Vercel use **Add New → Project**, select the approved repository and set Root Directory to frontend. In **Settings → Environment Variables** use frontend/.env.production.example as the allowlist. Set VITE_API_BASE_URL to the Render HTTPS origin followed by /api/v1, VITE_DEMO_MODE=false and the two public Supabase values. The build guard validates these before Vite bundles code. Keep the install command npm ci --legacy-peer-deps. Verify direct SPA navigation and sign-out. Set the final Vercel origin in Render CORS and Supabase Site URL before testing. Redeploy only after approval.
- Hosted storage uses PostgreSQL for reports, history and event state and Supabase Storage for new PDFs. Hosted inference falls back to deterministic estimates. Trusted joblib artifacts remain local. No production dependency on ephemeral model files exists.
- Test cold starts and bad network conditions. Reads may be retried. If a write timed out, refresh and reconcile it first. Review logs and storage ACLs, then verify the seven roles, session expiry and clinician assignment with separate sessions. See [Render runtime](https://render.com/docs/python-version) and [Vercel Vite guidance](https://vercel.com/docs/frameworks/frontend/vite).

## 5 · GitHub preparation

Suggested About description

> Hospital operations portfolio built with React and FastAPI. Seven roles, transactional scheduling and billing, synthetic ML evaluation, n8n outbox, PostgreSQL staging and Power BI exports.

Suggested topics include fastapi, react, typescript, postgresql, healthcare-analytics, scikit-learn, power-bi and n8n. Before any push, inspect staged files, remove environment files, private downloads and snapshots, and rerun the secret scan. Local commits do not authorize publication.
