# MediSync AI

A hospital operations simulator built with React, TypeScript and FastAPI. Explore the same fictional hospital through seven roles, from booking a visit to reviewing demand across departments.

**Live demo** | Pending publication | `https://<your-vercel-project>.vercel.app`

[Run locally](#run-the-portfolio-locally) | [Deployment guide](docs/PORTFOLIO_DEPLOYMENT.md) | [Model evaluation](docs/MODEL_EVALUATION.md)

![MediSync role picker](docs/screenshots/demo.png)

## The problem

A receptionist needs an available slot, a doctor needs the next patient, and a pharmacist needs an accurate stock count. When each desk keeps separate records, a single visit can produce inconsistent queues, stock levels and invoices. MediSync links these events through a common relational model and exposes a different workspace to each role.

## A two-minute tour

Choose **Try Live Demo** and select a role. Each choice opens a private copy of Meridian Hospital with 1,000 synthetic patients, 30 doctors, 100 beds and over 5,000 appointments. No account is required.

| Role | Try this |
| --- | --- |
| Hospital Administrator | Open Business intelligence, change the date range and ask the AI assistant about revenue. |
| Super Administrator | Review access and inspect the six notification previews in Automation Centre. |
| Receptionist | Register a fictional patient, select a doctor and book a future slot. |
| Doctor | Call the waiting patient, start a consultation and issue a sample prescription. |
| Nurse | Review the ward census and record sample vitals. |
| Pharmacist | Dispense the seeded prescription and inspect the stock log. |
| Patient | Review upcoming visits, prescriptions and invoices. |

**Switch role** discards your changes. Each session lasts up to 30 minutes and ends on a server restart. Use fictional details only. Payments and notifications are simulated. This educational project has no clinical use.

## Dashboards

![Hospital operations dashboard](docs/screenshots/portfolio.png)

| Business intelligence | Pharmacy forecast |
| --- | --- |
| ![Analytics](docs/screenshots/analytics.png) | ![Inventory demand](docs/screenshots/forecast.png) |

![Bed capacity planning](docs/screenshots/capacity.png)

## Architecture

```mermaid
flowchart LR
  V[Visitor] --> UI[React and TypeScript on Vercel]
  UI -->|HTTPS and session token| API[FastAPI on Render]
  S[(Supabase demo fee catalog)] -. optional read .-> Seed[Synthetic hospital generator]
  Seed --> Base[(SQLite template)]
  Base -->|copy on login| DB[(Private session database)]
  API -->|SQLAlchemy| DB
  API --> Reports[PDF and spreadsheet reports]
  API --> ML[Wait and no-show estimates]
  API --> AI[Operational summaries]
  AI -. numeric KPIs only .-> G[Optional Gemini ranking]
  DB --> Outbox[Automation outbox]
  Outbox --> Preview[Local n8n payload previews]
```

- **Frontend** uses React, Vite, TypeScript, Inter and Lucide. Responsive navigation, searchable tables and charts support desktop and mobile exploration.
- **Backend** uses FastAPI, Pydantic and SQLAlchemy. Role checks protect booking, OPD queues, inpatient admissions, bed allocation, stock transactions, billing and reports.
- **Database** links hospitals, profiles and departments to visits, admissions, prescriptions and invoices. Unique indexes protect appointment slots and delivery keys. The public demo copies the generated database per visitor. An optional separate Supabase PostgreSQL project supplies only department fees. The original authenticated Supabase configuration remains separate. See [database design](docs/DATABASE_DESIGN.md).
- **AI** computes KPIs locally. Gemini can order a validated list of aggregate keys for six briefing topics. Raw questions, patient records and identifying fields stay out of the provider request. Local ordering handles disabled AI, rate limits and provider failures.
- **ML** estimates waiting minutes and no-show probability from historical department and time-of-day groups. The public model uses an 80/20 chronological split and reports mean absolute error and Brier score. Medicine and bed forecasts use rolling baselines. The [offline training pipeline](ml/README.md) supports deeper experiments with scikit-learn. Synthetic evaluation does not establish real-world accuracy.
- **Automation** records events in an outbox. The demo shows confirmation, cancellation, reminder, low-stock, staff notice and daily report fields without sending requests. The [inactive n8n workflow](n8n/medisync-cloud.json) is available for review.

## Run the portfolio locally

Use Python 3.12 and Node.js 22 or 24. From a clean checkout, open two PowerShell terminals at the repository root. No hosted account, migrations or credential files are required.

**API**

```powershell
Set-Location backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-production.txt
$env:APP_ENV="portfolio"
$env:DEMO_MODE="true"
$env:FRONTEND_URL="http://localhost:5173"
$env:GEMINI_ENABLED="false"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8027 --workers 1 --no-access-log
```

**Web app**

```powershell
Set-Location frontend
npm.cmd ci --legacy-peer-deps
$env:VITE_PORTFOLIO="true"
$env:VITE_DEMO_MODE="true"
$env:VITE_API_BASE_URL="http://127.0.0.1:8027/api/v1"
npm.cmd run dev -- --port 5173 --strictPort
```

Open [localhost:5173](http://localhost:5173). The [health endpoint](http://127.0.0.1:8027/api/v1/health) returns `{"status":"ok"}` after the synthetic hospital is ready. Never load staging environment variables into these terminals.

## Verification

- In a separate clean terminal under `backend` install `requirements.txt` and run `python -m pytest -q` using the virtual environment.
- Under `frontend` run `npm run lint` and `npx playwright test check-cloud.spec.mjs`. Run `node demo-check.mjs` with both local servers and Microsoft Edge installed.
- At the repository root run `node --test n8n/workflow.test.mjs` for offline workflow tests.
- Follow the [hosted build checks](docs/PORTFOLIO_DEPLOYMENT.md) before publication.

## Future enhancements

- Compare demand forecasts across seasonal synthetic datasets.
- Add guided, role-specific tours and broader screen-reader coverage.
- Measure concurrent-session capacity and dashboard load times on the hosted free tier.

[API reference](docs/API_DOCUMENTATION.md) | [ML review](docs/ML_REVIEW.md) | [Power BI](docs/POWER_BI_SETUP.md) | [Interview preparation](docs/INTERVIEW_PREPARATION.md)
