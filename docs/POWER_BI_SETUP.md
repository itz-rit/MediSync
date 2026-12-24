# Power BI setup

Open [the BI guide](../powerbi/README.md) for column semantics, Power Query, relationships, PostgreSQL instructions and four report designs. DAX measures are in powerbi/measures.dax. Run the export script from backend after migration 004 or later. Only synthetic exports are supported.

## Web KPI dictionary

- The selected range is inclusive, using the hospital calendar. A visit is a token-bearing appointment or a completed visit. Completion, cancellation and missed percentages divide the relevant appointment status by all bookings including pending visits.
- Wait measures token creation to consultation start. Duration measures start to finish. Missing timestamps are excluded. Workload counts bookings by current doctor and department. Utilisation divides noncancelled bookings by nominal half-hour slots on working days excluding leave. It ignores capacity overrides and past schedule revisions.
- Occupancy now divides occupied physical beds by total beds. Trend counts admissions active at day end. Stay averages discharged stays ending in the period. Ward and stock summaries remain hospital-wide under department filters.
- Turnover in units divides outgoing units by average reconstructed opening and closing units. This mixes units across batches and is not financial inventory turnover. Stockout percentage is zero-quantity batches divided by all batches.
- Revenue sums simulated payments by receipt date in INR. Department attribution uses the invoice. Outstanding and collection use current payment totals on invoices issued during the selected period. Collection divides paid by invoiced value. An undefined denominator yields null.

Report periods are controlled by the date filters. Inventory, expiry and prediction reports contain current or latest training snapshots. Only the daily operations report is scheduled. No working PBIX file is claimed.
