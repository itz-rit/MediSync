# Database design

```mermaid
erDiagram
 HOSPITAL ||--o{ PROFILE : authorizes
 DEPARTMENT ||--o{ DOCTOR : assigns
 PATIENT ||--o{ APPOINTMENT : books
 DOCTOR ||--o{ APPOINTMENT : serves
 APPOINTMENT ||--o| QUEUE_TOKEN : creates
 PATIENT ||--o{ ADMISSION : has
 BED ||--o{ ADMISSION : hosts
 PATIENT ||--o{ INVOICE : owes
 INVOICE ||--o{ PAYMENT : receives
 MEDICINE ||--o{ STOCK_TRANSACTION : changes
 AUTOMATION_EVENT ||--o{ AUTOMATION_EXECUTION_LOG : attempts
```

The tenant key is hospital. Domain records have UUID strings and local hospital timestamps. Amounts use integer paise. Partial unique indexes protect active slots and open admissions. The SQLite transaction starts with BEGIN IMMEDIATE. PostgreSQL uses a transaction-scoped advisory lock on the main operational write path. This conservative lock can reduce throughput.

Revisions 001 and 002 establish the core tables, account data and settings. Revision 003 adds reservations, delivery keys, validation pairs, conversation metadata, report files and disabled accounts. Revision 004 creates ten aggregate views. Revision 005 enables PostgreSQL RLS and revokes direct client reads. Local SQLite has no RLS. The API must enforce access in both modes.

The audit identified an oversized portal component, string-based generic actions, broad workspace reads, no distributed rate limits, absent document scanning and settings stored as JSON. New modules have separate route files. Existing workspace reads and client pagination remain scaling constraints. Revision 001 imports live metadata, so check both empty and upgraded schemas when changing tables. Restore a tested backup instead of attempting destructive downgrade.
