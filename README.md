# MediSync AI

A seven-role hospital operations portfolio built with **React, TypeScript, FastAPI and SQLAlchemy**. It links a booking to a queue token, a consultation, a stock movement and a simulated payment. The same database supplies reports and synthetic ML evaluations.

[Demo walkthrough](docs/DEMO_SCRIPT.md) · [Release checklist](docs/PORTFOLIO_RELEASE.md) · [Power BI design](powerbi/Report-preview.pdf) · [Model review](docs/ML_REVIEW.md)

![Hospital administrator overview with synthetic visits, bed and inventory metrics](docs/screenshots/overview.png)

## Business problem

When reception, wards and pharmacy keep separate ledgers, a cancellation can leave a stale token, a transferred bed can stay occupied and a payment can disappear from the daily summary. MediSync demonstrates consistent state transitions and checks the results across seven roles. All records are synthetic and all payments simulated.

## What to explore

- Register a patient, select a free slot, check in and call a token. Doctors control notes and prescriptions.
- Reserve and transfer a bed, discharge the patient and reconcile charges. Pharmacy enforces expiry and stock constraints.
- Compare operational KPIs, preview eleven report types, download PDF, CSV or Excel and inspect the persistent event queue.
- Review experimental model performance and ask approved aggregate questions with local fallback.

|Medicine demand|Ward capacity|
|---|---|
|![Batch demand estimates](docs/screenshots/forecast.png)|![Bed forecast by ward](docs/screenshots/capacity.png)|

## Architecture

```mermaid
flowchart LR
 UI[React and Vite] --> API[FastAPI]
 API --> DB[(SQLite demo or PostgreSQL staging)]
 API --> Auth[Local sessions or Supabase Auth]
 API --> Files[Private Storage in cloud mode]
 API --> Estimates[Scikit-learn demo artifacts]
 API --> Aggregates --> Gemini[Optional Gemini SDK]
 DB --> Outbox --> Worker --> N8N[Optional n8n webhook]
 DB --> Views --> Workbook[Power BI datasets]
```

## Evidence and limits

The included snapshot has 1,000 patients, 30 doctors, 10 departments, 5,060 appointments, 100 beds and 150 medicine batches. The synthetic seed is generated locally. No SQLite database is required in Git.

![Operations analytics](docs/screenshots/analytics.png)

The application uses Pandas, NumPy, scikit-learn and joblib. Original validation chose linear regression for waiting time (9.23 minutes MAE) and a forest for no-show classification (0.510 ROC-AUC). A separate time-ordered review with validation and test gaps found 9.15 minutes MAE, 0.443 no-show ROC-AUC, 2.73 and 4.79 units of demand error, and 0.85 and 2.46 beds of direct occupancy error at seven and thirty days. Review candidates differ from deployed models. The no-show result is below chance. These estimates must not drive clinical decisions.

The dedicated Supabase staging database reached Alembic 005 with an initial 18,097 synthetic rows. All seven staging roles signed in through React and FastAPI. The [workflow rehearsal](docs/STAGING_VALIDATION.md) added 87 records before subsequent assistant tests. Keep the worker stopped until the 13 pending events are reviewed. [Gemini KPI ordering](docs/GEMINI_INTEGRATION.md) was tested through the local staging portal. Public deployment and n8n delivery remain unverified. No independent audit or clinical validation is claimed.

### Local Supabase staging

Use only the dedicated synthetic project. Keep both ignored production environment files local. Set the frontend API base to `http://localhost:8000/api/v1` and `VITE_DEMO_MODE=false`. From separate terminals at the repository root run the following commands, one pair per terminal.

```powershell
cd backend
.\.venv\Scripts\python.exe run_staging.py
```

```powershell
cd frontend
node --env-file=.env.production node_modules/vite/bin/vite.js --host localhost --strictPort
```

Open http://localhost:5173 and use a staging email account. Writes persist in Supabase. The API launcher forces staging, reads the backend Gemini opt-in and keeps n8n off. It runs without migrations or imports. Keep the worker stopped. Use the [deployment checklist](docs/PORTFOLIO_RELEASE.md) for hosted origins and release checks.

## Reproduce the demo

Run these Windows PowerShell commands on a clean checkout from the project root with Python 3.12 and Node 22 or newer.

```powershell
py -3.12 -m venv backend/.venv
backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
npm.cmd --prefix frontend ci --legacy-peer-deps
Push-Location backend
.\.venv\Scripts\python.exe init_demo.py
Pop-Location
backend/.venv/Scripts/python.exe ml/train_all.py
```

Start `npm run api` and `npm run dev` in separate terminals. Open http://localhost:5173. The public local credentials below are disabled in cloud mode. For staging, use [the environment and hosting guide](docs/PORTFOLIO_RELEASE.md). Vercel uses frontend as its root. Render uses backend. Do not enable external services for the local demo.

## Additional references

With the existing Windows dependencies and initialized database, run `npm run api` and `npm run dev` in separate terminals from the project root. Open http://localhost:5173.

Start with [the project overview](docs/PROJECT_OVERVIEW.md), [user manual](docs/USER_MANUAL.md), [API guide](docs/API_DOCUMENTATION.md), [model results](docs/MODEL_EVALUATION.md), [Power BI instructions](powerbi/README.md) and [deployment gates](docs/DEPLOYMENT_GUIDE.md).

On a clean checkout create backend/.venv with Python 3.12 and install backend/requirements.txt into it. Use npm ci --legacy-peer-deps in frontend. In this workspace the dependencies and local model artifacts already exist.

Use synthetic data only. Keep both services on loopback. The local accounts below work only with development SQLite and DEMO_MODE=true. Never use these credentials with real patient records. Run init_demo.py to apply Alembic migrations and provision missing logins. The existing seed is preserved.

|Role|Username|Password|
|---|---|---|
|Super Administrator|super|Meridian!26-super|
|Hospital Administrator|admin|Meridian!26-admin|
|Receptionist|reception|Meridian!26-reception|
|Doctor|doctor|Meridian!26-doctor|
|Nurse|nurse|Meridian!26-nurse|
|Pharmacist|pharmacy|Meridian!26-pharmacy|
|Patient|patient|Meridian!26-patient|

Sessions expire after one hour. Sign out to revoke a session immediately. The local client stores the bearer token in session storage. Production login is outside this demo. The backend retains the Supabase JWT verification path.

From the project root in PowerShell, start the API with the existing virtual environment.

```powershell
Set-Location backend
.\.venv\Scripts\python.exe init_demo.py
.\.venv\Scripts\python.exe -m uvicorn app.main:app
```

In another terminal run the frontend.

```powershell
Set-Location frontend
npm.cmd run dev -- --strictPort
```

Open http://localhost:5173. The seed creates 60 appointments on the initialization date. It preserves existing data on subsequent runs. Choose a future date if today's slots have ended. Registering a patient saves their record before the booking form opens. Check-in is available on the appointment date and adds a waiting token to the OPD queue.

Run `npm.cmd run build` in frontend and `.\.venv\Scripts\python.exe -m pytest -q` in backend.

## Working with the portal

Use the Appointments screen for bookings. The doctor account is assigned to the first seeded cardiology doctor. To find that doctor, sign in as doctor and inspect assigned visits. Check in on the booked date. Open the waiting token under OPD queue, call it and start the visit. Issue any prescription before completing the consultation. All clinical text must come from the user. A pharmacy user can dispense the selected batch once. Stock is measured in units and financial entry fields accept rupees with two decimal places. The API stores integer paise. Invoices show rupees. Payments are simulated. Open a prescription or invoice and use Print / Save PDF in the browser.

Use Admissions to allocate a free bed. Transfer or discharge from the active admission record. Release places the previous bed in Cleaning. Use Beds to update its status. Reservations hold a bed for a selected patient until cancellation, admission or expiry. Discharge takes manually entered admission and bed charges.

The public display at http://localhost:5173/#display shows doctor names and tokens only. It refreshes every ten seconds. Signed-in screens refresh workspace data every minute and after changes. The reception schedule also has its own refresh button.

## Optional processes

On an isolated local demo only, run `.\.venv\Scripts\python.exe worker.py` from backend to process the outbox on a one-minute schedule. Leave N8N_ENABLED=false to simulate delivery. Daily reports default to 18:00 hospital time. See [n8n instructions](docs/N8N_INTEGRATION.md) before enabling any live endpoint.

From the repository root run `backend\.venv\Scripts\python.exe ml\train_all.py` to train again. This creates a new model version and validation samples. Use `.\.venv\Scripts\python.exe export_bi.py` from backend to refresh the Power BI exports. Run `node advanced-check.mjs` in frontend after training to verify advanced navigation with seeded data. Leave GEMINI_ENABLED=false for local responses.

## Browser checks

Start the two services above and run `node verify.mjs` from frontend with Microsoft Edge installed. For the write workflow, start `.\.venv\Scripts\python.exe browser_fixture.py` from backend in a separate terminal, wait for http://127.0.0.1:8019/fixture to return isolated and then run `node workflows.mjs` in frontend. Restart the fixture before each run. It creates a temporary SQLite hospital and fixes the appointment clock to 08:00 local hospital time. Browser test traffic is routed to port 8019.

See IMPLEMENTATION_PLAN.md for API and verification notes.

