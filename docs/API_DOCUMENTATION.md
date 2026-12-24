# API contract

See http://localhost:8000/docs for the executable schema. All paths are relative to /api/v1. Send Authorization with Bearer followed by the session token. Use JSON requests, YYYY-MM-DD dates, the hospital timezone and integer paise for operational writes. The UI converts INR. Standard errors include 401 for expired login, 403 for forbidden roles, 404 for inaccessible records, 409 for conflicts, 422 for invalid values and 429 for throttling.

|Method|Route|Use and access|
|---|---|---|
|GET|/health|Public database connectivity status|
|POST|/login, /logout|Local login and password, then token revocation|
|GET|/workspace|Records scoped to the authenticated profile|
|GET|/schedule, /slots|Day schedule for reception or doctor and day availability for booking users|
|POST|/patients|Reception and administrators submit name, phone and dob|
|POST|/appointments, /visits/{aid}/reschedule|Submit patient, doctor, day and slot. Rescheduling is reception-only including administrators|
|POST|/appointments/{aid}/{action}|check-in, cancel or no-show|
|POST|/actions/{action}|Role-specific record changes. See IMPLEMENTATION_PLAN.md and the reservation note below|
|GET|/documents/{id}, /display|Authorized base64 PDF or public local token board|
|GET|/analytics/overview, /appointments, /departments, /revenue, /occupancy, /inventory under /analytics|Administrators pass optional start, end and department filters|
|POST|/ml/waiting-time, /ml/no-show|Send appointment UUID under appointment. Reception and administrators can use both. Assigned doctors can estimate wait|
|GET|/ml/medicine-demand, /ml/bed-occupancy, /ml/metrics|Pharmacy and admins for stock, reception and nurses and admins for capacity, admins for model comparisons|
|GET|/ai/insights|Administrator operational suggestions|
|POST|/ai/chat|Administrator question field with 2 to 300 characters|
|GET|/automation/workflows, /automation/executions|Administrator channels, counters and logs|
|POST|/automation/test, /automation/events/{id}/retry|Administrator notification test or failed-event retry|
|GET|/reports, /reports/{id}/download|Administrator catalog, history or authorized binary download|
|POST|/reports/generate|Send name from catalog, start, end, department, format and preview boolean|
|GET|/system|Super administrator account status and recent audit log|
|POST|/system/users/{id}/toggle, /system/notice|Super administrator enable or disable another user or publish a staff message|

Reserve with POST /actions/reserve and string fields bed, patient and minutes from 1 to 1440. Cancel with /actions/bed and status Available. Editing doctor overrides accepts comma-separated ranges such as 0=8-12,1=10-17. Report formats are pdf, xlsx and csv. Rate limits run per process. The worker is a separate executable.
