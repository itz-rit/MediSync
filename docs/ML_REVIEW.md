# Final model review

The original [validation comparison](MODEL_EVALUATION.md) selected winners and reported performance on the same dates. That can overstate generalization. The review uses an earlier validation window and evaluates its winner on later dates. It preserves the original data, model files and API behavior. This is a retrospective sensitivity check on a familiar dataset, not evidence from a prospective trial.

From the repository root set $env:REVIEW_AS_OF="2026-12-24" and run backend/.venv/Scripts/python.exe ml/review.py. See [all candidate scores](../ml/evaluation/review.json). The script uses the first 65% of distinct eligible dates for training, the next 20% for selection, and the final 15% for testing. Forecast training and selection leave horizon-sized gaps. It uses only training categories, handles absent columns and tests median, prevalence, rolling mean and unchanged occupancy baselines. Demand uses every third ordinal date as in the earlier comparison. No additional synthetic outcomes were generated.

|Task|Test rows|Selected by validation|Test result|Reference on the same dates|
|---|---:|---|---|---|
|Wait|595|Linear|MAE 9.150 minutes, RMSE 10.528, R² -0.009|Median MAE 9.185|
|Missed visit|694|Logistic, unweighted|AUC 0.443, precision, recall and F1 all zero at 0.5|Constant AUC 0.500|
|Demand 7 days|2,250|Random forest|MAE 2.733 units, R² 0.340|Rolling MAE 4.803|
|Demand 30 days|2,100|Gradient boosting|MAE 4.787 units, R² 0.235|Rolling MAE 8.755|
|Ward occupancy 7 days|270|Random forest|MAE 0.850 beds, R² 0.663|Persistence MAE 2.293|
|Ward occupancy 30 days|252|Training median|MAE 2.456 beds, R² -0.194|Persistence MAE 2.456|

### What affects the results

- **Wait.** Randomized durations and waits have weak relationships to queue features. The improvement over a constant median is only about two seconds. Earlier completions and arrivals are used, but real inference uses a shorter history and doctor headcount is only a proxy for coverage.
- **No-show.** Approximately 13.16% of eligible visits were missed. The final confusion matrix was [[595, 0], [99, 0]]. The review forest's AUC fell from 0.756 in training to 0.480 in testing. Historical booking timestamps coincide with visit slots and the seed has no reminder evidence. These two constant features were omitted in this audit. Historical attendance is reconstructed in service-date order. Booking-time scores in a real pilot must be rebuilt using only outcomes known at the exact prediction instant.
- **Inventory.** Negative movements are recorded in synthetic batches roughly every nineteen days. The apparent gain may reflect cadence. Validate against timestamped issues, losses and actual supplier delays. The stock reconstruction also assumes a known starting balance in the observation window.
- **Beds.** This review directly evaluates future occupied beds per ward. The application combines independent admission and discharge estimates. Do not attribute the direct scores to that live calculation. Synchronized admissions and overlapping test horizons can make aggregate errors look unusually stable. At 30 days the validation winner tied unchanged occupancy on test and had negative R².
- **Release decision.** Keep estimates experimental. Do not prioritize patients, cancel bookings or authorize procurement from these outputs. Keep live reminder automation disabled until its false-positive cost, calibration and consent rules have been reviewed. Collect real operational timestamps under appropriate governance before any production model selection.
