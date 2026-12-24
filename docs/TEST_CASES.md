# Verification record

Run python -m pytest -q from backend using the project virtual environment. The baseline run passed 24 cases. The final run passed all 46 cases, including 22 release tests for production flags, signed JWTs, SDK failures, storage headers and webhook receipts. External services were replaced with test doubles. PostgreSQL was separately exercised with a real local server. Existing integrated tests retain multiple related assertions.

|Suite|Coverage|
|---|---|
|test_reception.py|Login enforcement, role denial, registration, conflicts, cancellation and duplicate check-in|
|test_workflows.py|Doctor schedules, departments, patient visibility, uploads, queue transitions, prescription permissions, expiry, dispensing, transfers, invoices, payment reconciliation, logout and session expiry|
|test_advanced.py|Seven role parameters, three simultaneous write races, reservations and expiry, idempotency, simulated delivery, mocked webhook authentication and retries, invalid prediction IDs, absent models, numeric feature inputs, local assistant, date validation, three report types, PostgreSQL table DDL compilation, rate limit and malformed PDF|

Run npm run lint and npm run build in frontend. Run node verify.mjs for all seven role menus. With a fresh browser_fixture.py process ready on port 8019 run node workflows.mjs. It uses a temporary database and verifies full outpatient and inpatient paths and browser print output. Run node advanced-check.mjs with the trained synthetic database to open advanced screens, issue one prediction and a local assistant query, preview a report and check overview widths of 1440, 820 and 390 pixels. This script writes prediction and chat metadata.

Current Edge checks cover keyboard sign-in and a theme switch. They do not replace screen-reader testing, contrast auditing, every error state, device testing or load tests. The database concurrency tests use SQLite and independent clients on a temporary file. The separate backend/rehearse_postgres.py run exercised all five migrations, ten views, client grants, RLS flags and refusal of a repeated import on an isolated Windows PostgreSQL 19 cluster. Hosted policies and concurrent PostgreSQL requests remain untested. Webhooks use a mocked transport. External delivery, Gemini, Power BI Desktop, Supabase, Vercel and Render remain unverified.

The separate node accessibility-check.mjs browser check passed. It checks both login labels, the primary sign-in button contrast (5.19 to 1), the loading state, an intercepted 503 response and recovery through Retry. This samples one color pair. All eleven report previews returned successfully, including empty periods. Reopening the synthetic workbook with OpenPyXL found ten sheets.
