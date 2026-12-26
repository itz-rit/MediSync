# Synthetic staging rehearsal

On 26 December 2026 the dedicated staging database remained on Alembic 005. No migration or import was repeated. The baseline was 18,097 application rows. The test added 87 rows, bringing the total to 18,184. All 99 foreign keys remained validated and a separate scan found zero orphan references.

## Retained test records

Use the synthetic patient name and batch code `MSQA-261226-A` to locate the test. The private object is referenced by the patient document named `MSQA-261226-A.pdf`. Follow the patient, medicine, invoice and appointment foreign keys. The generated Daily operations report and its separate private PDF copy were downloaded and compared byte for byte. The ignored local file `tmp/MSQA-261226-A.json` contains the run's ID references. Never publish it.

| Workflow | Verified result |
| --- | --- |
| Registration and appointments | One new patient, one rescheduled then cancelled booking and one completed visit. Duplicate slot returned 409. |
| OPD and consultation | Check-in, call, start, prescription and completion persisted. Patient start attempt returned 403. |
| Pharmacy | Received five test units. A request for six returned 409 and rolled back the invoice and prescription changes. Dispensed two, leaving three. Repeat dispense returned 409. |
| Admission | An available bed moved through occupied and cleaning back to available. Discharge persisted. |
| Billing | Three invoices and three matching simulated payments. Overpayment returned 409. |
| Documents | Administrator retrieval passed. Patient report download and pharmacist document access returned 403. |
| Analytics | Administrator briefing matched 15 aggregate KPIs. Patient access returned 403. The SDK was mocked for ordering and timeout fallback. |

The worker stayed off. Thirteen pending outbox events have distinct deduplication keys. They cover two created and two confirmed events, one each for rescheduling, cancellation, completion, admission, discharge and low stock, and three invoices. Do not replay, consume or delete them without review. Obtain approval before destructive cleanup of any records or storage objects.

## Security findings

- Email authentication was enabled and signup disabled. All seven roles opened their mapped workspace. Only Super Administrator could read the system endpoint. A real signed token tested with a verification clock past expiry returned 401. Logout invalidated the refresh token. FastAPI now checks the signed session and user against [Supabase sessions](https://supabase.com/docs/guides/auth/sessions) to reject signed-out JWTs immediately.
- The browser roles had no effective read or write privileges on the 52 application tables or 10 public application views. Application tables and storage.objects had RLS enabled. No storage object policies were present. The privileged backend checks document permissions.
- The migration metadata grants were removed and verified. See the verification record below.
- The application negotiated TLS to the session pooler. PostgreSQL reported a non-loopback client with SSL off on that session. The [localhost exception](https://supabase.com/kb/troubleshooting/non-tls-ipv6-connections-active-while-ssl-enforcement-is-enabled-c0ee80) does not explain this result. Ask Supabase to confirm upstream transport protection. No conclusion about other network encryption follows from pg_stat_ssl alone.
- The [verified TLS retest](SECURITY_AND_PRIVACY.md#postgresql-transport-verification) succeeded with the downloaded CA for both endpoints. Direct PostgreSQL reported TLS 1.3. The pooler upstream finding remains open.
- A read-only direct connection confirmed Alembic 005 at head, 18,184 rows in 52 RLS-enabled application tables, all 99 foreign keys validated and zero orphan references. All seven enabled profiles matched distinct confirmed Auth accounts and the local role map. No login or account change was needed. All 10 public views match revision 004. The earlier count of 12 included two extension views.
- The direct connection rechecked migration metadata. No grants remained for anon, authenticated or PUBLIC, including through memberships or column grants. SELECT failed under both browser roles. The migration role retained ownership access, schema CREATE and metadata DML. No further revocation was necessary.
- Local preflight accepted only the configured origin in the tested pair. Hosted HTTPS, CORS, Auth Site URL and redirect settings still require validation on approved hosts.

This rehearsal covers synthetic data only. It provides no clinical certification or authorization for real patient data.

## Migration metadata permissions verified on 26 December 2026

The approved staging change ran in a transaction scoped to the Alembic version table.

```sql
REVOKE ALL PRIVILEGES ON TABLE public.alembic_version
FROM anon, authenticated RESTRICT;
```

Each browser role previously held SELECT, INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER and MAINTAIN. Both roles now have zero effective privileges on the table. Neither role had other role memberships. There were no PUBLIC grants or column-level grants. The database and table owners and all other table grants were unchanged.

After commit, a new connection checked each role using SET LOCAL ROLE in a read-only transaction. SELECT and plain EXPLAIN for INSERT, UPDATE and DELETE all failed with SQLSTATE 42501. The TRUNCATE privilege check returned false for both roles. No destructive statement was executed.

Alembic current with check_heads enabled returned 005 (head) before and after the change. The migration role retained ownership access, schema CREATE and metadata SELECT, INSERT, UPDATE and DELETE. No migration ran. No version rows, hospital records or authentication accounts were changed.
