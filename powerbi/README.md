# MediSync BI workbook

[Four-page PDF preview](Report-preview.pdf) · [Build the model in Power BI Desktop](BUILD_REPORT.md)

Import datasets/MediSync.xlsx in Power BI Desktop with Get Data → Excel → Transform. Select the ten vw_ sheets and promote the first rows to headers if necessary. Alternatively use one CSV per query with UTF-8 encoding. Convert day to Date, IDs to Text, counts to Whole number, wait_minutes and forecasts to Decimal number and revenue_inr to Fixed decimal. Refresh the snapshots by running export_bi.py in backend.

For PostgreSQL choose Get Data → PostgreSQL, supply the approved host, database and read-only credentials over TLS. Grant access only to scoped aggregate views. These views include the hospital key and are not tenant isolation boundaries. Restrict each report to one authorized hospital.

## Relationships and dictionary

Use a calendar with one unique row per day linked 1 to many to every day column, single direction. Create distinct hospital, department, doctor, medicine and ward ID dimension tables in Power Query using Reference, Choose Columns, Append and Remove Duplicates. Relate each to matching keys on facts. Never join two fact tables directly.

- daily_patient_visits counts issued tokens by appointment day. appointment_performance groups bookings by day and status. department_performance adds the current doctor's department.
- doctor_utilisation counts occupied half-hour slots per doctor and day. Use the web KPI for the schedule denominator. patient_waiting_times provides the mean minutes and sample count per doctor and day. no_show_analysis provides missed and total bookings.
- bed_occupancy counts beds by current ward and status. inventory_consumption sums absolute negative movements by batch ID and day.
- revenue_summary sums collected rupees by payment day and department. forecast_performance contains sampled holdout pairs by model task, winning algorithm and day. Filter to one task before measuring error.

## Four report layouts

1. Executive Hospital Overview. Cards for visits, revenue, occupancy and no-shows. Daily visit line and department booking bars.
2. Patient and Appointment Analytics. Stacked statuses by date, weighted wait by doctor and missed visit trend.
3. Resource and Inventory Analytics. Ward status matrix, units used by batch and predicted versus actual validation scatter with task slicer.
4. Financial Performance. Monthly revenue line, department contribution and daily collection matrix.

Use the calendar slicer only on dated visuals. The workbook and DAX are preparation assets. No PBIX was built.

