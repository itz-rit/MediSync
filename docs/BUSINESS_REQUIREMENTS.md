# Business requirements and traceability

|Owner|Need|Acceptance evidence|
|---|---|---|
|Reception|Book a free slot and issue one waiting token|A competing booking conflicts and a second check-in fails|
|Doctor|See assigned patients and record a consultation|An unrelated record is unavailable and a prescription requires Consulting|
|Nursing|Move an inpatient without double allocation|One active bed per admission and cleaning after release|
|Pharmacy|Dispense against an issued order|One deduction, no expired or negative stock|
|Finance|Track simulated collections|Partial payment reconciles and overpayment conflicts|
|Administrator|Understand operations and share aggregates|Date filters, report preview, downloads and execution history|
|Patient|See personal history and book a visit|Patient-scoped reads and own-patient booking|
|Super administrator|Control accounts and investigate changes|Toggle, staff notices and audit log|

## Decision rights

Humans choose appointments, clinical content, dispensing, admission, discharge and purchases. Predictions are for operations only. Model scores must never restrict access. A high score can enqueue a reminder. The source of truth is the hospital database. Google Sheets is a downstream copy. Pilot success requires stakeholder agreement on KPI definitions and independent comparison against observed baselines.
