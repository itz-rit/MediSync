# Publish the MediSync AI portfolio

Use this guide for a new public demo from the existing GitHub repository. The older authenticated staging setup is separate. Keep its environment files, projects and database untouched.

**GitHub About description**

> Hospital operations simulator with seven one-click roles, isolated synthetic records, OPD and inpatient workflows, demand forecasts and optional Gemini insights. React, FastAPI and SQLAlchemy.

## Free plans and limitations

- [Vercel Hobby](https://vercel.com/docs/plans/hobby) suits a personal, non-commercial student portfolio. Use a personal GitHub repository accessible to the Hobby account.
- [Render Free](https://render.com/docs/free) provides 750 free instance hours per workspace per calendar month. An idle service spins down after 15 minutes. Waking it and generating the hospital can take a minute or longer. The local filesystem is ephemeral and the demo intentionally resets on restart. Use one web service and one worker process. No separate background service is needed.
- [Supabase Free](https://supabase.com/pricing) lists two active free projects and 500 MB per database. Inactive projects may pause after a week. If there is no free project slot, skip the catalog and keep the built-in fees.
- [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing) varies by model. Choose a free-tier model that supports structured JSON, check [your limits](https://ai.google.dev/gemini-api/docs/rate-limits) and leave billing disabled. The default experience works without an API key.

No hosted account, quota, build or deployment was verified on your behalf. Keep all plans free. If a provider asks for an upgrade, leave the optional integration disabled.

## 1. Prepare the repository after publication approval

1. Review the working tree with `git status --short` and `git diff --check`. Include both new portfolio example files, the new Python modules, tests, SQL, screenshots and deployment guide. Exclude all real environment files, keys, databases, exports containing credentials and virtual environments.
2. After approval, commit the reviewed changes and push the intended branch to the existing GitHub repository. Confirm that GitHub shows `render.yaml`, `backend/app/portfolio.py` and `frontend/vercel.json` at that revision. The locally recorded remote branch predates these changes.
3. Use new Render and Vercel projects. Do not attach a staging environment group or copy staging secrets.

## 2. Optional Supabase PostgreSQL catalog

1. In [Supabase](https://supabase.com/dashboard) create a new Free project dedicated to this portfolio. Save its database password privately. The running API does not need that password.
2. Open SQL Editor > New query. Review [demo_catalog.sql](../backend/demo_catalog.sql), confirm the new project name and run the script once. It creates ten synthetic fee rows, enables RLS and grants anonymous readers SELECT only.
3. In Connect or Project Settings copy the project URL and the [publishable key](https://supabase.com/docs/guides/api/api-keys) beginning with `sb_publishable_`. Use them as `DEMO_CATALOG_URL` and `DEMO_CATALOG_KEY` on Render.
4. The API reads only department numbers and bounded integer fees at startup. If Supabase is unavailable the generator uses INR 600.00 per consultation. Check the cardiology fee in Doctors after startup. The supplied catalog sets INR 850.00.

Visitor records, sessions and edits are confined to temporary SQLite copies on Render. Supabase stores only the optional catalog. The independent authenticated edition still supports PostgreSQL-backed workflows. Never set DATABASE_URL, SUPABASE_SERVICE_ROLE_KEY, Supabase Auth variables or n8n secrets for this demo.

## 3. Render API

1. In [Render](https://dashboard.render.com/) choose New > Web Service. Connect GitHub, grant access to the existing repository, select it and choose the approved branch (normally main).
2. Choose a unique service name such as `medisync-portfolio`, a nearby region, Python 3, root directory `backend` and the **Free** instance. Set auto-deploy to Off. Alternatively create a new Blueprint using the root [render.yaml](../render.yaml) and review its settings. Use only one approach.
3. Enter these commands in the web service settings.

**Build command**

```sh
pip install -r requirements-production.txt
```

**Start command**

```sh
uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1 --no-access-log
```

4. In Advanced set Health Check Path to `/api/v1/health`. Do not add a pre-deploy command, Alembic migration, disk or cron job.
5. Set the following environment variables. The [backend example](../backend/.env.portfolio.example) contains local development values.

| Render variable | Value or source |
| --- | --- |
| PYTHON_VERSION | `3.12.13`, matching the tested interpreter |
| APP_ENV | `portfolio` |
| DEMO_MODE | `true` |
| FRONTEND_URL | Temporarily `https://pending.invalid`. Replace with the exact Vercel production origin in step 5 |
| N8N_ENABLED | `false` |
| N8N_EMAIL_ENABLED | `false` |
| GEMINI_ENABLED | `false` initially |
| DEMO_CATALOG_URL | Optional new Supabase project URL without trailing slash |
| DEMO_CATALOG_KEY | Optional new project's publishable key |
| GEMINI_API_KEY | Optional server-only key from [Google AI Studio](https://aistudio.google.com/apikey) |
| GEMINI_MODEL | Optional exact model ID listed in AI Studio for your free project |
| PORT | Provided by Render automatically |

6. Create the service. Wait for Live and open `https://<render-host>/api/v1/health`. Expect `{"status":"ok"}`. Copy the actual Render HTTPS origin.
7. For optional AI ranking, set the model and API key together and enable `GEMINI_ENABLED=true`. Only aggregate KPI names and numbers are sent. Ranking is limited to three calls per minute and 30 per rolling day per process. Restarts reset those counters. Provider quotas still apply. Local summaries remain available on failure.

## 4. Vercel frontend

1. In [Vercel](https://vercel.com/new) select Add New > Project, import the same GitHub repository and select the approved production branch.
2. Set Root Directory to `frontend` and Framework Preset to Vite. Use Node 24.x. The checked-in [vercel.json](../frontend/vercel.json) sets install to `npm ci --legacy-peer-deps`, build to `node check-cloud.mjs && npm run build` and output to `dist`.
3. Set only these three Vite variables for Production. Use the actual Render URL including `/api/v1` without a trailing slash. These values are compiled into public JavaScript.

| Variable | Value |
| --- | --- |
| VITE_PORTFOLIO | `true` |
| VITE_DEMO_MODE | `true` |
| VITE_API_BASE_URL | `https://<render-host>/api/v1` |

4. Select Deploy. Copy the stable production domain from Project > Settings > Domains. Avoid branch preview URLs. Any later frontend environment change needs a new build.

## 5. Connect and verify

1. On Render open Environment, replace `FRONTEND_URL` with the exact Vercel origin such as `https://<project>.vercel.app` and save with restart. Omit paths and trailing slashes. The API allows one origin. The temporary placeholder intentionally blocks browser access before this step.
2. In a private window try Hospital Administrator, inspect analytics and expand a notification preview. In a second private browser create a fictional patient through Receptionist. Confirm the first session cannot see the new patient after refresh.
3. Verify Switch role, the Doctor queue, Pharmacy dispensing, Nurse wards and Patient records. Repeat on a phone. Confirm that no real payment, n8n webhook or email occurs.
4. Replace the README placeholder and GitHub About website with the working site URL after verification. Use the description above for the repository.

## Hosted build checks

In PowerShell from the repository root, use the actual hosted API URL for a release build. The example URL below is intentionally unreachable and only tests compilation.

```powershell
Set-Location frontend
$env:VITE_PORTFOLIO="true"
$env:VITE_DEMO_MODE="true"
$env:VITE_API_BASE_URL="https://example.invalid/api/v1"
node check-cloud.mjs
npm.cmd run lint
npm.cmd run build
npx.cmd playwright test check-cloud.spec.mjs --workers=1
Set-Location ..
.\backend\.venv\Scripts\python.exe backend/scan_release.py frontend/dist
```

## Troubleshooting

- **No dashboard after login**. Open the health URL first, allow the API to wake, then retry once. Check the exact origin and API suffix before rebuilding.
- **Session expired**. A restart, 30-minute lifetime or role switch ends the session. The next entry creates a fresh copy. The API accepts up to 24 active copies and 120 POST requests per copy, excluding logout.
- **Local AI or default fees**. Check free-tier availability and optional settings. Never paste provider keys into Vercel, tickets or screenshots.
- **Empty deployment or missing module**. Confirm the reviewed commit was pushed and that the root directories match the instructions. The public API does not load a local joblib artifact.
