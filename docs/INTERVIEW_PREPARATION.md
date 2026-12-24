# Deloitte interview preparation

Adapt the first-person examples to the work you personally performed. Describe AI-assisted development accurately. Use the evidence in TEST_CASES.md and MODEL_EVALUATION.md.

## Thirty-second introduction

MediSync AI is a hospital operations prototype that connects reception, clinicians, wards, pharmacy and billing. I focused on how a booking becomes a visit, a stock movement and a reconciled payment. The project uses React and FastAPI with synthetic data. I tested concurrent writes, built reports and compared predictive models. The main lesson was learning where the evidence supports automation and where a human still needs to review the result.

## Two-minute explanation

Imagine a hospital where appointments live in a spreadsheet and the people managing beds, stock and payments each keep separate records. The biggest risk is losing a change at a handoff. For this prototype, I mapped the process from registration to payment and defined the owner of each decision.

The application links seven roles to a shared hospital database. Reception sees available slots. The doctor starts a consultation from a queue token. Pharmacy dispensing reduces inventory and creates a charge in the same transaction. A separate inpatient flow records admission, transfer, discharge and billing. A persistent event queue gives an existing n8n workflow a way to receive updates. Live delivery is still a staging task.

I used synthetic history to compare waiting time, attendance, stock demand and bed-flow models. The no-show model achieved an ROC-AUC of about 0.51, so I would not recommend relying on it. That result points to the need for better booking timestamps and verified reminder history. Administrators can inspect the scores and compare operational metrics without exposing patient histories to the assistant.

The evidence includes 46 backend tests, two browser workflows and a Power BI workbook with ten aggregate sheets. The next stage would involve stakeholder validation, PostgreSQL and integration testing, independent privacy review and a controlled pilot. I would measure reconciliation discrepancies and manual effort before claiming business benefits.

## Résumé example

Developed a seven-role React and FastAPI hospital operations prototype using 5,060 synthetic appointments. Implemented transactional scheduling, inventory and billing, compared operational forecasting models, prepared ten BI views and validated outpatient and inpatient scenarios with Playwright.

## STAR example

**Situation** A shared scheduling and inventory prototype needed to preserve existing records while handling competing requests.

**Task** Extend the workflow through billing and demonstrate consistent state under conflict.

**Action** Add database constraints, transactional checks, scoped reads, an event outbox and automated concurrent request tests. Trace one visit across roles and verify stock and cash after payment.

**Result** The synthetic race tests accepted a single write where appropriate. The isolated browser case moved stock from eight to six units and reconciled ₹604 in simulated payments. Those figures are test fixtures. The financial benefit of adoption remains unmeasured.

## Technical questions

1. **Why use FastAPI?** Pydantic validates request bodies and the OpenAPI schema makes route testing reproducible.

2. **Why SQLAlchemy Core?** Explicit statements let one transaction update multiple ledgers without hiding the tenant predicate.

3. **How do you prevent double booking?** Check availability and enforce separate active patient-slot and doctor-slot unique indexes.

4. **What if two users allocate one bed?** Serialize the write and enforce a unique open allocation. One request receives a conflict.

5. **How do you prevent negative inventory?** Recheck quantity inside the transaction and retain a nonnegative database constraint.

6. **How does a patient see only personal records?** Resolve the authenticated profile and constrain reads and related invoice queries to its patient ID.

7. **Why use opaque sessions locally?** A server-side record can be revoked immediately. Only a digest of the bearer token is stored.

8. **What changes in cloud authentication?** Supabase issues the token. The API checks its signature, issuer, audience, subject and expiration before loading the profile.

9. **How are credentials protected?** Backend secrets stay outside the Vite bundle. Public demonstration passwords must only work against development SQLite.

10. **How do you handle rupees?** Parse at most two fractional digits and send integer paise. The backend checks totals and overpayment using integers.

11. **How do you handle daylight changes?** The demo stores hospital-local timestamps. A multi-timezone rollout needs UTC instants and explicit local scheduling rules.

12. **Why an outbox?** A transaction can commit the business change and pending event together even if the remote service is offline.

13. **Can delivery happen twice?** Yes. A crash after acknowledgment can cause replay, so the receiver must persist the event ID.

14. **What prevents a stuck delivery?** The worker gives a claim a five-minute lease and retries due events.

15. **How do you validate uploaded documents?** Decode, cap size, parse pages and reject encrypted or suspicious files. Add scanning before real use.

16. **How is data leakage reduced?** Train on earlier dates, use preceding attendance records, lag statistics and leave a horizon gap for forecasts.

17. **Why include a baseline?** A simple queue estimate or rolling mean provides an interpretable comparison under identical validation dates.

18. **Why choose MAE?** It reports average absolute error in minutes or stock units. RMSE draws attention to larger misses.

19. **What does negative R² mean?** Squared error exceeded the error from predicting the evaluation mean.

20. **Why is no-show ROC-AUC low?** The seed generates outcomes largely independently of the features and provides no useful lead-time or reminder history.

21. **Is the no-show output calibrated?** No. Class weighting and synthetic history can distort probability estimates. Validate calibration on a separate dataset.

22. **Why omit XGBoost?** Weak signals and small sample sizes give little justification for another dependency before improving data quality.

23. **What is the demand target?** Sum outgoing units over the next seven or thirty days for a medicine batch.

24. **How is occupancy estimated?** Combine predicted admissions and discharges with current occupancy per ward. Evaluate net occupancy independently before operational use.

25. **How do you handle a missing artifact?** The API reports availability and switches to deterministic estimates.

26. **How can Gemini change the response?** It may prioritize known numeric KPI keys. It cannot submit SQL or create clinical text in the response.

27. **Where do reports come from?** Shared aggregate queries provide the preview and the backend renders ReportLab PDFs, OpenPyXL sheets or CSV.

28. **How does the application scale?** Today the workspace transfers large authorized snapshots. Introduce server pagination, cached aggregates and measured database indexes.

29. **What integration issue did testing uncover?** A weekday method was passed to a trained estimator. Edge exposed it and a regression test now verifies numeric inputs.

30. **What is the next technical gate?** Execute migrations and concurrency tests on disposable PostgreSQL, verify storage permissions and test signed-in staging workflows.

## Business analyst questions

1. **What process would you study first?** Map the path from appointment request to collection and identify every handoff that rekeys patient details.

2. **Who owns the requirements?** Reception owns slots, doctors own consultation content, nursing owns bed status, pharmacy owns stock and finance owns reconciliation.

3. **How would you elicit requirements?** Interview each role, observe a shift with permission and replay exceptions in a workshop.

4. **How would you prioritize scope?** Protect identity, scheduling, allocations and payments first. Add predictions only once data capture is reliable.

5. **What is a useful acceptance criterion?** Given one free slot, when two bookings race, exactly one is committed and the other receives a conflict.

6. **How would you calculate cancellation rate?** Divide cancelled appointments by bookings in the selected service-date cohort. Agree on pending visits and late changes.

7. **What distinguishes a visit from a booking?** A visit requires check-in evidence or completion. A future reservation is a booking only.

8. **How do you reconcile revenue?** Compare payment ledger totals by receipt date to simulated collections, then inspect residual invoice balances separately.

9. **How do you define stockout risk?** Compare projected consumption with available units and supplier lead time. Flag the gap for review.

10. **How would you assess automation value?** Measure manual touches, completion time, duplicate messages and failed delivery rates before and after a controlled pilot.

11. **What if two reports disagree?** Check filters, timestamps, join grain, duplicate rows, refunds, eligibility rules and the latest refresh.

12. **How would you handle conflicting stakeholder priorities?** Record decision rights, quantify exposure and agree on a testable policy with a named owner.

13. **How would you reduce adoption risk?** Pilot with one department, train users with synthetic scenarios and log support issues at each handoff.

14. **What would you include in UAT?** Normal flows, cancellations, duplicate booking, expired stock, denied access, transfer conflicts and partial payment.

15. **How would you measure waiting time?** Compare check-in timestamp with consultation start and report sample counts, medians and high percentiles.

16. **How would you communicate a poor model?** Present its errors beside a baseline, explain the limitations and recommend collecting more representative evidence.

17. **Why preserve human approval?** Forecasts can be wrong. Stock purchases and clinical decisions have consequences beyond model accuracy.

18. **What does a traceability matrix contain?** Requirement, stakeholder, process step, acceptance condition, test reference, result and sign-off owner.

19. **When should the project go live?** Only after migration rehearsal, security and privacy reviews, reconciliation, user acceptance and a rollback drill.

20. **What impact can you claim now?** I can report measured synthetic results and successful technical tests. Business savings require a real baseline and pilot.
