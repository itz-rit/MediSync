# Connect the existing n8n workflow

No exported workflow JSON or live URLs were present. Preserve the existing Google Sheets, email and daily report nodes. Validate the mapping below against a copy of the actual workflow before activation. This repository implements the publisher side. No live delivery has been verified.

1. Leave N8N_ENABLED=false for a local exercise. In backend start `.venv/Scripts/python.exe worker.py` in a separate console after migrating. It polls every minute. Test connection in Automation Centre creates a notification test immediately. Confirm the result says Simulated. The worker does not run inside the API.
2. Add POST Webhook triggers to the existing appointment, notification and report branches. Use Header Auth with X-MediSync-Secret and a private random secret of at least 32 characters. Require HTTPS. Keep this secret outside the frontend. Store Idempotency-Key durably and suppress previously processed IDs before sending any message. Acknowledge only after accepting the event durably. Return 2xx for an already processed event.
3. Set N8N_APPOINTMENT_WEBHOOK_URL, N8N_NOTIFICATION_WEBHOOK_URL and N8N_DAILY_REPORT_WEBHOOK_URL to their production trigger URLs. Set N8N_WEBHOOK_SECRET, N8N_TIMEOUT=8 and DAILY_REPORT_TIME=18:00 in both API and worker environments. Enable N8N_ENABLED=true only after checking recipients, pending events and delivery authorization. Restart both processes. In local mode missing URLs simulate their respective channels. In non-demo enabled mode a missing URL enters retry handling. Simulated events are terminal and will not replay.
4. Route by body.event and read body.record as the hospital record UUID. The existing appointment request branch should call the authenticated /api/v1/slots and /api/v1/appointments APIs through an authorized application session. Reconcile the sheet after the database accepts a booking. Never use the sheet to override a 409. The outbound webhook secret does not authorize API access. Do not store a demo login in n8n.
5. Keep an approved mapping of appointment IDs to destinations on the receiving side. For report.daily the record is a report ID. Retrieve it with GET /api/v1/reports/{id}/download using a separately authorized administrator session. Recipient mapping, unattended service credentials and workflow-side changes require the workflow owner. No email addresses, appointment notes, diagnoses or files are in events.

Example envelope with illustrative UUIDs

```json
{"id":"d9b2e8e1-4132-43d2-8b76-6be1fbe07224","event":"appointment.confirmed","created":"2026-12-24T09:00:00","record":"377c0557-bb00-4a44-824c-8abf402e379b"}
```

Appointment events use created, confirmed, rescheduled, cancelled, reminder, completed and no_show after the appointment. prefix. Avoid sending two confirmations for created and confirmed. Patient events use patient.admitted and patient.discharged with the admission ID. Inventory events use inventory.low_stock and inventory.expiring with the batch record ID. invoice.created contains the invoice ID. connection.test uses a random reference. All use the same envelope.

## Existing workflow handoff

Keep the staging worker stopped. Even simulation consumes pending events. Review all 13 pending rehearsal IDs before authorizing processing. Use a sanitized export of the existing workflow to check node mappings. Remove credentials, webhook paths, pinned results and recipient details before sharing.

| Trigger | Receiver action |
| --- | --- |
| appointment.confirmed | Send one confirmation through the existing appointment branch. Suppress appointment.created as a duplicate notification. |
| appointment.cancelled | Cancel any scheduled reminder and route the cancellation. |
| appointment.reminder | Check current booking status and the authorized destination before delivery. |
| admin.notice | Route a Super Administrator notice reference to the administrative test branch. The event omits the text. |
| inventory.low_stock | Route the medicine batch reference to the stock branch. |
| report.daily | Use a separately authorized report reader. Avoid duplicate daily schedules. |

Run a non-delivering copy with an explicit test recipient allowlist. Require the three HTTPS endpoints and shared header secret together. Return a test error before durable acceptance, verify the same idempotency key on retries, then acknowledge duplicate IDs without repeating actions. Never forward the service role key.

## Verification

Use a non-delivering test branch. Compare webhook ID to the execution log. Test notification connectivity separately from booking and daily report events. The worker selects appointments for tomorrow and batches expiring in 30 days. The latest daily report is built once per hospital per day after the configured time. A high score can enqueue a reminder on explicit scoring. The worker leases a record for five minutes. Automatic retries use 60, 120 and 240 seconds, then Failed after the fourth unsuccessful attempt. Manual retry retains the event ID. In staging, deliberately return an error and confirm this behavior and duplicate suppression. Delivered means the webhook accepted the request. It is not proof of mailbox delivery.
