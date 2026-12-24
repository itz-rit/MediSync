# Software requirements

Use Python 3.12, the dependencies in backend/requirements.txt, a Node installation compatible with the locked frontend dependencies, npm and Edge for browser scripts. The local services bind to loopback. SQLite supports the demo. Deployment preparation targets PostgreSQL through psycopg, an HTTPS frontend and a private storage bucket.

Functional requirements include expiring sessions, server-side permission checks, scheduling, queue transitions, inpatient transfers, inventory movements, integer-paise billing, aggregate analytics, synthetic model scoring, report history and reliable notification handoff.

Quality requirements include atomic writes, duplicate prevention, recoverable migrations, restrained data exposure, clear failure states and deterministic operation when external services are disabled. Acceptance checks are described in TEST_CASES.md. Set response-time and availability targets only after a production-sized load study. Keyboard use, screen readers, retention, recovery time objectives and jurisdiction-specific requirements require additional assessment.
