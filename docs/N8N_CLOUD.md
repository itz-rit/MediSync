# MediSync on n8n Cloud

This export is for synthetic staging only. Leave it unpublished, keep both delivery flags false and leave the worker stopped. A worker can consume pending events even in simulation. Do not use the 13 rehearsal records.

## Configure an inactive copy

1. In the authorized Cloud workspace open Workflows, create a new workflow, then choose the editor menu (...) > Import from File. Select n8n/medisync-cloud.json. Save the draft. Confirm 20 nodes, three POST triggers and one Gmail action. Leave the old workflow separate.
2. In Appointments choose Header Auth > Create new credential. Name the credential MediSync inbound. Set the header Name to X-MediSync-Secret and Value to the existing N8N_WEBHOOK_SECRET from the protected staging settings. Save and select this same credential in Notifications and Daily reports. Keep Respond set to Using Respond to Webhook Node.
3. In Check outbox and claim choose Generic Credential Type > Header Auth > Create new credential. Name it MediSync callback. Set Name to X-MediSync-Callback and Value to the separate N8N_CALLBACK_SECRET. Save and select it in Record Gmail acceptance too. Keep redirects disabled. Never paste secrets in expressions, node notes or workflow files.
4. A separate, approved HTTPS staging API is required. In both HTTP Request nodes replace only https://staging.example.invalid with its exact trusted origin. Keep the paths /api/v1/automation/mail/claim and /api/v1/automation/mail/receipt respectively. Never use localhost from Cloud. Do not expose the local launcher. Restrict ingress to the intended routes, enforce HTTPS and rate limits, redact headers and bodies, and trust forwarding headers only from the managed proxy. Ensure the API sees the external client IP and HTTPS scheme. A proxy presenting all clients as loopback defeats local-only checks.
5. In the isolated staging API process set APP_ENV to staging, DEMO_MODE to false, N8N_CLOUD_CALLBACKS to true, both independent secrets (32 or more characters each), and FRONTEND_URL to one exact HTTPS frontend origin without a trailing slash. Use a separate synthetic database. Leave N8N_ENABLED and N8N_EMAIL_ENABLED false, N8N_TEST_RECIPIENTS as [] and N8N_APPROVED_EVENTS as {}. These are process settings. The loopback launcher intentionally does not enable Cloud mode.
6. In Send approved email select Gmail OAuth2 API > Create new credential > Sign in with Google. Use Cloud managed OAuth and a dedicated test sender. Review the requested permissions, authorize and save. If Workspace blocks consent, have its administrator review the app. Keep Message > Send, HTML, and the imported To, Subject and Message expressions. No CC, BCC, attachments, attribution or automatic Gmail retry. Do not execute this node directly.
7. In each trigger copy the displayed Production URL into the corresponding deployment secret manager entry for future use. Appointments maps to N8N_APPOINTMENT_WEBHOOK_URL, Notifications to N8N_NOTIFICATION_WEBHOOK_URL and Daily reports to N8N_DAILY_REPORT_WEBHOOK_URL. Verify the HTTPS host and respective suffixes /webhook/medisync/appointments, /webhook/medisync/notifications and /webhook/medisync/daily-reports. Do not overwrite the local configuration.
8. Under workflow settings disable saving successful, failed and manual executions and execution progress. Restrict editor access. Never pin data. Confirm Validate and set test mode contains const dryRun = true; and leave Publish untouched.

## After approval for a hosted preview

Use [the four-field preview format](N8N_INTEGRATION.md#controlled-preview-after-approval) from a fresh isolated fixture. Select Test URL > Listen for test event on one trigger. POST only to that displayed Test URL with the inbound header, Content-Type application/json and Idempotency-Key equal to the event UUID. Expect preview with no recipient, Gmail execution or journal claim. A wrong secret should be denied before the Code nodes. Repeat per channel. Never send callback credentials to the trigger.

## Delivery gate and recovery

A real send needs separate approval. The two flags, workflow dry-run switch, active lease, matching event and both recipient controls must agree. Example shapes use a non-routable address. Replace only in an approved isolated run.

- N8N_TEST_RECIPIENTS is a JSON array such as ["qa@example.invalid"].
- N8N_APPROVED_EVENTS maps a fresh synthetic outbox UUID to that same address, for example {"00000000-0000-4000-8000-000000000001":"qa@example.invalid"}.

Never source either from patient records. Review Automation Centre execution status. Transport failures before claim retry after 60, 120 and 240 seconds. After four failures use the administrator retry only after resolving the cause. For an open mail.claimed entry stop and reconcile against the sender's Sent folder and execution time. If acceptance is verified, an authorized operator can repeat only the receipt POST with the original id and claim UUIDs. An uncertain claim stays blocked. Never clear it or retry from Gmail. A sent receipt records provider acceptance only. No inbox or bounce tracking is configured.

[n8n managed OAuth](https://docs.n8n.io/integrations/builtin/credentials/google/oauth-single-service/) and [webhook configuration](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.webhook/)
