# Security review and residual risks

Use synthetic data only. No healthcare compliance certification, independent assessment or clinical release approval is represented.

Local sessions use random opaque tokens, hashed session identifiers and one-hour expiry. The demonstration uses scrypt with the profile UUID as salt and public account passwords. Sign-out deletes the matching session. Login and chat limits are in memory per process. Session tokens in sessionStorage remain exposed to script injection. Put independent throttling and size limits at ingress. Rotate keys, centralize rate limits and audit administrative access before public exposure.

Authorization checks run in FastAPI against the caller's hospital and assigned doctor or patient. Reception omits history and allergy fields. Pharmacy has no patient directory. The public local board returns token number, state and doctor name. Do not expose the development server. Validate cross-hospital isolation in a multi-tenant staging environment before deployment.

PDF files are base64-decoded and structurally parsed with a 2 MiB limit, a page cap and basic active-content checks. These checks do not establish malware safety. Provide scanning, quarantine, retention, storage cleanup and a download policy. An upload can become orphaned if a later database write fails. Treat report exports and event references as restricted data.

Supabase deployment uses backend-only service credentials, an owner connection and RLS with direct client access denied. Review grants and policies on the real instance. Production login requires externally provisioned profiles. The public demo display is disabled outside development.

The assistant matches allowed topics locally. Gemini receives only numeric KPI values and an internal topic and can order known keys. Patient identifiers, free text and model prose are excluded. Staffing, clinical, financial and purchasing decisions always require human review. Secrets belong in protected environment settings. Never commit local .env files, model binaries or database backups.
