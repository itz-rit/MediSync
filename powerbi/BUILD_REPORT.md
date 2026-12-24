# Build the four-page report in Power BI Desktop

Use [Report-preview.pdf](Report-preview.pdf) as the visual reference. The PDF was calculated from [MediSync.xlsx](datasets/MediSync.xlsx). It does not contain a Power BI semantic model. Desktop was unavailable for this run.

## Import and shape

1. Open a blank Desktop file. Select Home → Get data → Excel workbook. Select powerbi/datasets/MediSync.xlsx, check all ten vw_ worksheets and choose Transform Data. If the first row contains field names, choose Home → Use First Row as Headers once. Keep table names exactly as shown in README.md.
2. Set day to Date, bookings, beds, samples, visits, units, missed and used_slots to Whole Number, actual, predicted and wait_minutes to Decimal Number, and revenue_inr to Fixed Decimal Number. Keep identifiers and categories as Text. Verify the source is synthetic and only one hospital is present. Filter any additional hospitals at source before publishing.
3. For each dimension, right-click a source query → Reference. Choose Columns to keep only the key. For dimensions appearing in several sources append the individual one-column queries using Home → Append Queries as New. Select the key → Remove Duplicates, remove blanks, and rename the combined query. Disable load for temporary one-column references.
4. Build DimDepartment from department_performance and revenue_summary, DimDoctor from doctor_utilisation, patient_waiting_times and no_show_analysis, DimWard from bed_occupancy, DimMedicine from inventory_consumption and DimHospital from all ten hospital columns. Table names here omit the vw_ prefix for readability. Keep full UUIDs as join keys. If you display shortened IDs check uniqueness first. The exports contain no staff name mapping.
5. Close & Apply. Under Modeling → New table add the following expression, then mark Calendar as a date table on Date.

```dax
Calendar = CALENDARAUTO()
```

Add a calculated column Month = FORMAT('Calendar'[Date], "yyyy-MM"). Create one-to-many relationships with single-direction filtering from each dimension key to every matching fact column. Connect Calendar[Date] to the nine facts with day. Bed occupancy is a snapshot. Disable automatically detected fact-to-fact joins. Set the date slicer to Between and sync it across pages using View → Sync slicers. Use Format → Edit interactions to exclude the bed snapshot and unrelated department visuals.

6. Select the appropriate fact and use Modeling → New measure for each separate line in measures.dax. Format rates as percentages, wait and MAE to two decimals and revenue as INR. Use the rates in a single status-independent context. For the sample forecast set kind to one task, as units cannot be combined.

## Page layouts

Choose Canvas settings → 16:9. Use a navy title strip, four summary cards, then two wide visuals. Use teal for actuals and blue for comparison values. Show refresh time and the synthetic-data label.

|Tab|Cards|Left visual|Right visual|Filter behavior|
|---|---|---|---|---|
|Executive Hospital Overview|Visits, Revenue INR, Occupancy, Missed rate|Line with Calendar Month and Visits|Bar with DimDepartment and Department bookings|Department filters bookings and receipts only|
|Patient and Appointment Analytics|Bookings, Completed, Cancelled, Mean wait|Stacked columns by Calendar Month and appointment status with Bookings|Bar by DimDoctor and Used slots|Doctor filters slot and waiting facts. Show department-specific status from department_performance when a department is selected|
|Resource and Inventory Analytics|Beds, Available beds, Units consumed, MAE|Columns by month and Units consumed|Matrix by ward and status with Beds|Filter forecast_performance to demand7, use the stock item slicer only for units, and add an actual versus predicted scatter in a separate lower panel|
|Financial Performance|Revenue INR, Paid departments, Peak month INR, Active receipt days|Monthly line with Revenue INR|Department bar with Revenue INR|Department and receipt-date filters apply to every payment visual|

Open the report unfiltered and reconcile 5,060 bookings, 3,959 visits, 100 beds, 73 occupied beds and INR 4,186,700 in simulated receipts against the included snapshot. Check that a single department changes the financial page and a calendar change leaves the physical bed count unchanged. Confirm totals and save locally as MediSync.pbix only after these checks.

## Refresh

Run python export_bi.py from backend using the initialized synthetic demo and then python powerbi/preview.py from the root. In Desktop choose Home → Refresh. If the workbook moved, use File → Options and settings → Data source settings → Change Source. For an approved service workspace, configure an appropriate gateway for a local file or move the workbook to an authorized managed source. In the semantic model settings map the connection and credentials, set the schedule after export, then inspect refresh history. Publishing and gateway provisioning require separate approval. See [Microsoft Excel import](https://learn.microsoft.com/en-us/power-bi/connect-data/desktop-connect-excel) and [semantic model refresh](https://learn.microsoft.com/power-bi/connect-data/refresh-data).
