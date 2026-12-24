# Synthetic model engineering

See [the independent date-split review](ML_REVIEW.md) for comparative test results and deployment limits.

Run backend/.venv/Scripts/python.exe ml/train_all.py from the repository root after initializing the demo. The training script refuses non-demo mode. Only trusted local artifacts are safe to load. The joblib file name carries the training time. current.txt selects the active version. Database records retain metrics and scored appointment predictions. The evaluation JSON contains samples, model comparisons and importances. The training command updates those files. Refresh the Power BI snapshot separately.

## Data and validation

The original seeded history uses random seed 42. Waiting times and durations are synthetic. Historical booking creation equals slot time. Reminder outcomes are unavailable and encoded as zero. Admissions are batched, movements occur on roughly 19-day intervals, and supplier lead time is a seven-day placeholder. No additional patient records were synthesized. Ward membership substitutes for unavailable admission department data.

Visits are sorted by appointment time. Attendance counts use preceding rows. Waiting features count earlier department arrivals and prior completions. Headcount approximates doctor availability. The average uses previous completed durations and defaults to 17 minutes. Department indicators are one-hot encoded. Missing numeric values default to zero. The no-show score is uncalibrated, especially under class weighting. Low is below 0.35, medium below 0.65 and high at least 0.65.

Demand uses daily negative stock movements, reconstructed on-hand stock, month, weekday and trailing 7, 30 and 60 day means. Ward forecasts model incoming admissions and discharges separately using rolling history and occupancy. Expected occupied beds equal current occupied plus predicted admissions minus predicted discharges, rounded and floored at zero. Maintenance is excluded from capacity. Stockout assumes uniform demand over the next 30 days. Reorder is the positive part of monthly demand plus threshold minus stock. No purchase is placed.

The most recent fifth of distinct eligible dates is the validation window. Forecast training ends a full horizon before the split. Inventory origins are sampled every third ordinal day. Models use seed 42. Selection minimizes MAE or maximizes ROC-AUC. Baselines use a department queue approximation, smoothed missed attendance or a scaled 30-day rolling mean. No XGBoost dependency was added because the synthetic outcomes contain very little predictive signal. The evaluation set also selects the winner. It is not an independent final test.

## Limitations

The runtime fallback uses the individual doctor's preceding queue, smoothed prior attendance, trailing inventory use or unchanged bed occupancy. The learned forecasts are as-of-training snapshots. Retrain after data changes. No calibrated prediction intervals are available. Sample comparisons in the UI show held-out outcomes, not measured future production accuracy. Clinical validation has not been attempted. Do not use scores to withhold a visit or determine treatment.
