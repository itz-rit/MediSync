# System architecture

The React client uses FastAPI for all hospital writes. SQLAlchemy manages relational data, while Alembic upgrades the schema. The local process reads trusted joblib artifacts. The worker is a separate process. PostgreSQL stores generated reports. Private Supabase Storage holds uploaded staging PDFs, with object references in patient_documents.

## Trust boundaries

- This is synthetic staging only. The React app sends a signed access token to FastAPI. FastAPI verifies issuer, audience, signature, expiry and role, then checks the signed session and subject against auth.sessions and enforces the mapped profile and disabled status. The backend requires read access to session IDs and user IDs. Browser roles have no direct application table or view privileges.
- Logout ends the current Supabase session and clears browser storage. A revoked session fails even while its JWT remains within its signed lifetime. Network failure during logout can still leave a server session active.
- The backend uses a privileged database connection. RLS is enabled on application tables and the backend enforces role and hospital scope. Storage service credentials stay server-side.
- The [Gemini integration](GEMINI_INTEGRATION.md) sends a fixed topic and approved numeric aggregates or nulls through the Google Gen AI SDK. A per-request schema restricts the response to known keys. FastAPI validates the ranking and renders all figures and notes locally. Local staging honors the Gemini opt-in. The n8n worker remains stopped.

## System
```mermaid
flowchart LR
 User --> Portal[React portal] --> API[FastAPI]
 API --> Auth[Session or Supabase JWT]
 API --> DB[(SQL database)]
 API --> Models[Trusted model files]
 DB --> Worker --> N8N[n8n]
 API --> Aggregate --> Gemini
```

## Use cases
```mermaid
flowchart LR
 Patient --> Book
 Reception --> Book --> CheckIn
 Doctor --> Consult --> Prescription
 Pharmacist --> Dispense
 Nurse --> Transfer
 Administrator --> Analyze
 SuperAdmin --> Accounts
```

## Appointment
```mermaid
stateDiagram-v2
 [*] --> Confirmed
 Confirmed --> Confirmed: reschedule
 Confirmed --> Cancelled
 Confirmed --> NoShow
 Confirmed --> Waiting: check in
```

## OPD
```mermaid
stateDiagram-v2
 Waiting --> Called
 Called --> Skipped
 Skipped --> Called: recall
 Waiting --> Waiting: transfer
 Called --> Consulting
 Consulting --> Completed
```

## Inpatient
```mermaid
flowchart LR
 Free --> Reserved --> Occupied
 Reserved --> Free
 Free --> Occupied --> Transfer --> NewBed
 Occupied --> Discharge --> Invoice
 Discharge --> Cleaning --> Free
 Transfer --> Cleaning
```

## Automation
```mermaid
flowchart LR
 Write --> Transaction --> Outbox --> Claim
 Claim --> Simulate
 Claim --> HTTPS --> Acknowledged
 HTTPS --> Retry --> Claim
 Retry --> Failed --> ManualReview
```

## Model pipeline
```mermaid
flowchart LR
 SyntheticDB --> Features --> TemporalSplit --> Candidates --> Validation --> Selection --> Artifact --> API
 Validation --> Metrics
```

## Analytics pipeline
```mermaid
flowchart LR
 DB --> ScopedQueries --> KPIs --> Dashboard
 KPIs --> Reports
 DB --> Views --> Exports --> PowerBI
```

## Deployment target
```mermaid
flowchart LR
 Vercel --> RenderAPI
 Vercel --> SupabaseAuth
 RenderAPI --> PostgreSQL
 RenderAPI --> PrivateStorage
 PostgreSQL --> RenderWorker --> N8NCloud
```

See DATABASE_DESIGN.md for the entity diagram.
