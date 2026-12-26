# Security review and residual risks

Use synthetic data only. No healthcare compliance certification, independent assessment or clinical release approval is represented.

## PostgreSQL transport verification

On 26 December 2026, the downloaded `prod-ca-2021.crt` parsed as a single PEM X.509 CA certificate for Supabase Root 2021 CA. The CA flag and self-signature passed. Its UTC validity runs from 2021-04-28 10:56:53 to 2031-04-26 10:56:53. Keep the local copy outside Git. Compare the SHA-256 fingerprint with a fresh trusted dashboard download before distributing the CA and plan rotation before expiry.

Certificate SHA-256 fingerprint: `807025ad50d4ed219d2c9c7d299c004f824eb00cf7f65afef607d07b72e6cafa`.

| Tested route on port 5432 | Client chain and hostname | PostgreSQL pg_stat_ssl for the same session |
| --- | --- | --- |
| Direct IPv6 | Verified, TLS 1.3 | SSL true, TLS 1.3, TLS_AES_256_GCM_SHA384 |
| Session pooler | Verified, TLS 1.3 | SSL false, non-loopback peer |

Both tests used the downloaded CA with libpq `sslmode=verify-full` and a separate hostname-checking TLS handshake. The pooler result covers the client hop only. Ask Supabase about upstream protection before relying on that route. See the [deployment instructions](DEPLOYMENT_GUIDE.md#verified-database-transport) and [Supabase SSL guide](https://supabase.com/docs/guides/platform/ssl-enforcement).

## Application controls

Local sessions use random opaque tokens, hashed session identifiers and one-hour expiry. The demonstration uses scrypt with the profile UUID as salt and public account passwords. Sign-out deletes the matching session. Login and chat limits are in memory per process. Session tokens in sessionStorage remain exposed to script injection. Put independent throttling and size limits at ingress. Rotate keys, centralize rate limits and audit administrative access before public exposure.

Authorization checks run in FastAPI against the caller's hospital and assigned doctor or patient. Reception omits history and allergy fields. Pharmacy has no patient directory. The public local board returns token number, state and doctor name. Do not expose the development server. Validate cross-hospital isolation in a multi-tenant staging environment before deployment.

PDF files are base64-decoded and structurally parsed with a 2 MiB limit, a page cap and basic active-content checks. These checks do not establish malware safety. Provide scanning, quarantine, retention, storage cleanup and a download policy. An upload can become orphaned if a later database write fails. Treat report exports and event references as restricted data.

Supabase deployment uses backend-only service credentials, an owner connection and RLS with direct client access denied. Review grants and policies on the real instance. Production login requires externally provisioned profiles. The public demo display is disabled outside development.

The assistant matches allowed topics locally. Gemini receives only numeric KPI values and an internal topic and can order known keys. Patient identifiers, free text and model prose are excluded. Staffing, clinical, financial and purchasing decisions always require human review. Secrets belong in protected environment settings. Never commit local .env files, model binaries or database backups.
