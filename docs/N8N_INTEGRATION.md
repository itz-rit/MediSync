# MediSync AI and local n8n

Import [medisync-automation.json](../n8n/medisync-automation.json) as a **new, inactive workflow**. The original Hospital Appointment.json remains local and unchanged. It contains instance-specific values and is excluded from Git. The replacement keeps Gmail, removes the Google Sheets trigger and hardcoded assignment, and uses the current MediSync appointment and doctor records.

For hosted n8n use the [Cloud setup](N8N_CLOUD.md). Both versions now require a separate JSON array of exact test addresses in N8N_TEST_RECIPIENTS for any send.

## Import without activating

1. Start your existing local n8n and open [the editor](http://localhost:5678). Choose **Workflows > Create workflow**. In the editor's **...** menu select **Import from File** and choose `n8n/medisync-automation.json`. Use a new workflow to avoid replacing the original. Save without publishing. Leave the Google Sheets workflow separate and do not run both against the same bookings.
2. Create two different random secrets in a password manager, each at least 32 characters, preferably 32 random bytes encoded as hex. Store them in the ignored backend file and n8n credentials only. Never enter these values in a Code node, browser configuration, exported workflow or screenshot.
3. Open **Appointments**. Keep **POST**, **Header Auth**, and **Using Respond to Webhook Node**. Under the Header Auth credential selector choose **Create new credential**. Give the credential a descriptive title such as MediSync inbound. Set its **Name** field to `X-MediSync-Secret` and its **Value** to the exact N8N_WEBHOOK_SECRET. Save. Select that same credential in **Notifications** and **Daily reports**.
4. Open **Check outbox and claim**. Keep **Generic Credential Type > Header Auth**. Create a second credential named MediSync callback. Set **Name** to `X-MediSync-Callback` and **Value** to N8N_CALLBACK_SECRET. Select it in **Record Gmail acceptance** too. These requests use loopback FastAPI only. Neither header is a Supabase credential.
5. Open **Send approved email**. Select an authorized Gmail OAuth2 credential in n8n or create one using the steps below. Keep the dynamic To, Subject and HTML Message expressions. Leave CC, BCC, attachments, automatic retries and attribution off.
6. Check that **Validate and set test mode** contains `const dryRun = true;`. Keep workflow execution data saving off. The input to a manual trigger can still display authentication headers, so restrict editor access and never pin, export or share execution data. Do not click Publish, execute Gmail directly, or start the worker.

## Gmail OAuth2 on localhost

Select an existing authorized test-sender credential if one is available. Otherwise, in an authorized Google Cloud project, enable the Gmail API, configure Google Auth Platform branding and audience, and keep an external app in Testing with the approved sender as a test user. Create a **Web application** OAuth client. In the n8n Gmail OAuth2 credential dialog copy the **OAuth Redirect URL** exactly into Google's Authorized redirect URIs. With default local settings this is `http://localhost:5678/rest/oauth2-credential/callback`. Paste the OAuth client ID and client secret into the n8n credential dialog only. Choose **Sign in with Google**, authorize the approved sender and save. Google OAuth test users control who can connect the sender. They do not authorize email recipients.

See [n8n workflow import](https://docs.n8n.io/workflows/export-import/), [Webhook settings](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.webhook/) and [self-hosted Google OAuth setup](https://docs.n8n.io/integrations/builtin/credentials/google/oauth-single-service/).

## Local configuration

Edit the existing entries in `backend/.env.production`, adding missing names once. Preserve existing secrets. Generate values only for missing entries. Do not change the database, Gemini or frontend settings.

```dotenv
N8N_ENABLED=false
N8N_EMAIL_ENABLED=false
N8N_APPROVED_EVENTS={}
N8N_TEST_RECIPIENTS=[]
N8N_CLOUD_CALLBACKS=false
N8N_WEBHOOK_SECRET=
N8N_CALLBACK_SECRET=
N8N_APPOINTMENT_WEBHOOK_URL=http://localhost:5678/webhook/medisync/appointments
N8N_NOTIFICATION_WEBHOOK_URL=http://localhost:5678/webhook/medisync/notifications
N8N_DAILY_REPORT_WEBHOOK_URL=http://localhost:5678/webhook/medisync/daily-reports
N8N_TIMEOUT=8
DAILY_REPORT_TIME=18:00
```

These are the three persistent URL paths. They are inactive until publication is separately approved. For an authorized manual preview, select **Test URL** and **Listen for test event** on one trigger at a time. Use the URL shown there, replacing `/webhook/` with `/webhook-test/`. The test listener is temporary. Do not point a running worker at it.

Both services must be on the same machine, with n8n and FastAPI bound to loopback. A separate container's 127.0.0.1 would point to itself. Plain HTTP is allowed only in staging for the exact local webhook paths on localhost or 127.0.0.1 port 5678. Production requests require HTTPS. The callback defaults to local staging. Remote staging requires explicit HTTPS opt-in.

Run `.\.venv\Scripts\python.exe run_staging.py` from backend after changing the callback secret. This launcher reads the callback secret, preserves the Gemini setting and forces both delivery flags off. It does not launch the worker. An ordinary worker process reads process environment settings, not this file automatically. Keep it stopped.

## Controlled preview after approval

1. Use an isolated synthetic outbox fixture. Keep both flags false and dryRun true. Never use the original spreadsheet or live patient addresses. A valid preview requires an existing event. Arbitrary UUIDs fail the backend match.
2. Send a manual POST with Content-Type application/json, the inbound Header Auth credential and Idempotency-Key equal to the outbox event ID. Use exactly the four fields below, substituting the selected fixture values. The creation timestamp is the backend's local hospital timestamp to whole seconds. Do not put a recipient, doctor, email content, test switch or secret in the body.
3. Inspect **Design email** for the HTML preview. The webhook returns only a status. A preview omits the destination and does not reserve a delivery or execute Gmail. Repeating an isolated manual preview is safe. Never manually execute the Gmail node or retry a failed execution from Gmail.
4. Keep the worker stopped even for simulation. Processing with integration disabled or accepting a preview through the worker marks the outbox event Simulated, which is terminal. The existing Automation Centre connection test is not a general preview tool.

```json
{"id":"d9b2e8e1-4132-43d2-8b76-6be1fbe07224","event":"appointment.confirmed","created":"2026-12-24T09:00:00","record":"377c0557-bb00-4a44-824c-8abf402e379b"}
```

## Routing and data minimization

| Trigger | Accepted notification | Backend behavior |
| --- | --- | --- |
| Appointments | appointment.confirmed | One confirmation per appointment. Only a current, confirmed booking can qualify. |
| Appointments | appointment.cancelled | Only a cancelled booking can qualify. |
| Appointments | appointment.reminder | Recheck current status and time. Suppress cancelled, completed and past bookings. |
| Notifications | inventory.low_stock | Include batch name, current stock and threshold only while still low and unexpired. |
| Notifications | admin.notice | Include posting time and direct authorized staff to the portal. Keep free text private. |
| Daily reports | report.daily | Verify the saved Daily operations report. Include the date, current booking count and simulated receipts for that date. The saved report stays in the authenticated portal. |

Appointment emails use the current assigned doctor, slot and hospital time zone. The workflow never accepts patient identity, destination or doctor from the caller. It adds no scheduler. The existing worker owns reminders and the single daily schedule. Disable any overlapping legacy schedules before an authorized rollout. Appointment creation, reschedule, completion, no-show, admission, discharge, invoice, expiry and connection test envelopes are acknowledged as ignored. The test reference is 16 hex characters. Normal record references are UUIDs.

## Approval boundary and recovery

Live mail requires separate explicit approval. Keep the supplied launcher and export in preview mode. A future authorized live runner must provide a staging process environment for both the callback API and worker. It needs both enable flags true, independent inbound and callback secrets, and an approved mapping in N8N_APPROVED_EVENTS. The mapping is a JSON object from exact outbox event UUID to one approved test mailbox. Empty, missing, malformed or multiple destinations fail closed. No default destination exists. The workflow switch must also be explicitly changed for that approved run. Do not grant workflow editors unrestricted Gmail access.

The backend validates the complete envelope against the outbox and current Sending lease before granting live delivery. POST /api/v1/automation/mail/claim reserves a deterministic primary key in the existing journals table before Gmail. The claim scope includes hospital and event type, then appointment ID, notice ID, stock batch and date, or report date. The original event ID remains linked. A concurrent claim cannot send again. After Gmail accepts a message, POST /api/v1/automation/mail/receipt marks that claim sent. Gmail acceptance does not prove inbox delivery.

If Gmail or its acknowledgement fails, an unresolved claim blocks another send. Inspect the authorized sender's Sent folder and the claim before any manual recovery. Never automatically delete claims. This favors at-most-once dispatch over automatic recovery after an ambiguous failure. The sender leases for five minutes, retries after 60, 120 and 240 seconds and marks the fourth failure Failed. Retrying retains the event ID.

| Response | Meaning |
| --- | --- |
| 200 | preview, stale, ignored, duplicate or sent. Only a completed receipt or completed duplicate represents an accepted dispatch. |
| 400 / 415 / 422 | Malformed event, non-JSON request, unknown event or wrong channel |
| 401 / 403 | Authentication failure or missing delivery approval |
| 409 | Idempotency mismatch, outbox mismatch, expired lease or unresolved prior claim |
| 502 / 503 | Delivery needs reconciliation or callback unavailable |

## Outbox review on 26 December 2026

Read-only inspection found 32 simulated and 13 pending events, with 13 distinct deduplication keys and zero delivery attempts. Two confirmations refer to a cancelled and a completed appointment. Neither should send. A cancellation and one still-low stock alert remain potentially eligible but have no approved recipients. The remaining nine are two creation events, one reschedule, one completion, three invoices, one admission and one discharge. No reminder, administrative notice or daily report was pending. Do not replay or clear this rehearsal backlog without authorization.

## Offline verification

Run `node --test n8n/workflow.test.mjs` from the repository root and `python -m pytest -q test_mail_bridge.py` from backend with the project virtual environment. These tests use synthetic fixtures and no Gmail requests. The inactive JSON was imported and re-exported in a separate disposable n8n 2.12.3 SQLite profile. All 20 nodes and connections survived unchanged. Live webhook credentials, Gmail OAuth and actual delivery remain untested.
