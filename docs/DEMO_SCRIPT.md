# Ten-minute walkthrough

Prepare separate browser profiles for each account. Use synthetic data, local mode and simulated webhook delivery. Choose an available slot during hospital hours or show the isolated workflow test recording in the terminal. Do not backdate visits to bypass controls.

|Minute|Action|Point to explain|
|---|---|---|
|0–1|Open the admin dashboard and show the period|Identify the handoff problem and the distinction between bookings and visits|
|1–2|Register a synthetic patient and book the seeded doctor's slot|Discuss conflicts, weekday overrides and patient access|
|2–3|Check in and open the public board|Show token privacy, waiting order and the deterministic estimate|
|3–4|Call and start a consultation as the linked doctor|Show assignment checks and human-entered observations using test placeholders|
|4–5|Issue a demonstration prescription and dispense from pharmacy|Verify stock deduction and the invoice|
|5–6|Record a simulated payment and open the print view|Reconcile INR amounts against the payment history|
|6–7|Reserve, admit, transfer and release a bed|Explain uniqueness, expiration and cleaning status|
|7–8|Open Analytics and a department report|Explain the date cohort, denominator and actual data source|
|8–9|Open Model performance, then the assistant|Discuss synthetic limitations, near-random no-show scores and local fallback|
|9–10|Show Automation Centre and the Power BI workbook|Separate simulated delivery from live verification and describe the staging gates|

If there is no current appointment, use backend/browser_fixture.py with frontend/workflows.mjs for the transaction walk-through. Keep the main database unchanged during repeated demonstrations by using this isolated route.
