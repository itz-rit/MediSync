# System architecture

The React client uses FastAPI for all hospital writes. SQLAlchemy manages relational data, while Alembic upgrades the schema. The local process reads trusted joblib artifacts. The worker is a separate process. Generated files are currently stored in the database.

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
