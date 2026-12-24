# Validation results

Synthetic run 2026-12-24T20:42:34 in hospital local time. Bold entries won by lowest MAE or highest ROC-AUC. Confusion matrices use actual rows and predicted columns in attended, missed order. Wait errors are minutes. Demand errors are stock units per batch per horizon. Incoming and out errors are ward admissions and discharges per horizon. No direct occupancy error is inferred from the component scores.

|Task|Cutoff|Rows|Candidate|Measures|
|---|---|---:|---|---|
|waiting|2026-10-12|811|baseline|mae 18.9125, rmse 21.6405, r2 -3.1973|
|waiting|2026-10-12|811|forest|mae 9.2610, rmse 10.6304, r2 -0.0128|
|waiting|2026-10-12|811|boost|mae 9.2623, rmse 10.6082, r2 -0.0086|
|waiting|2026-10-12|811|**linear**|mae 9.2290, rmse 10.5939, r2 -0.0059|
|no-show|2026-10-12|937|baseline|precision 0.0000, recall 0.0000, f1 0.0000, auc 0.5010, matrix [[811,0],[126,0]]|
|no-show|2026-10-12|937|logistic|precision 0.1360, recall 0.6984, f1 0.2277, auc 0.4545, matrix [[252,559],[38,88]]|
|no-show|2026-10-12|937|**forest**|precision 0.1348, recall 0.6032, f1 0.2203, auc 0.5097, matrix [[323,488],[50,76]]|
|demand7|2026-10-21|3000|baseline|mae 4.6626, rmse 5.6411, r2 -0.3935|
|demand7|2026-10-21|3000|**forest**|mae 2.2745, rmse 3.6882, r2 0.4043|
|demand7|2026-10-21|3000|boost|mae 2.4566, rmse 3.6779, r2 0.4077|
|demand30|2026-09-30|2850|baseline|mae 8.7130, rmse 10.5248, r2 -1.4306|
|demand30|2026-09-30|2850|forest|mae 4.8419, rmse 5.9520, r2 0.2226|
|demand30|2026-09-30|2850|**boost**|mae 4.7613, rmse 5.8503, r2 0.2490|
|incoming7|2026-10-19|360|baseline|mae 3.2407, rmse 6.1220, r2 -0.3080|
|incoming7|2026-10-19|360|**forest**|mae 0.8796, rmse 3.4098, r2 0.5942|
|incoming7|2026-10-19|360|boost|mae 1.7962, rmse 3.2306, r2 0.6357|
|incoming30|2026-09-30|336|baseline|mae 13.6905, rmse 15.1115, r2 -3.0237|
|incoming30|2026-09-30|336|**forest**|mae 2.1541, rmse 5.8980, r2 0.3871|
|incoming30|2026-09-30|336|boost|mae 4.2734, rmse 6.3544, r2 0.2885|
|out7|2026-10-19|360|baseline|mae 1.7806, rmse 2.6607, r2 -6.2654|
|out7|2026-10-19|360|**forest**|mae 0.6085, rmse 2.7237, r2 -6.6135|
|out7|2026-10-19|360|boost|mae 0.7786, rmse 1.6250, r2 -1.7100|
|out30|2026-09-30|336|baseline|mae 13.0387, rmse 14.6480, r2 -3.4021|
|out30|2026-09-30|336|**forest**|mae 3.3260, rmse 6.4403, r2 0.1490|
|out30|2026-09-30|336|boost|mae 3.3291, rmse 6.0739, r2 0.2431|

The no-show model is close to random ranking. Do not rely on its probabilities. The waiting model barely improves on the queue formula in explanatory terms and has negative validation R². A negative R² means the observed validation mean would have yielded lower squared error. Seven-day discharge estimates are particularly unstable. The sparse, periodic stock history can make the task artificially predictable. Do not extrapolate to real operations.

See [methodology](ML_DOCUMENTATION.md) and [machine-readable comparisons](../ml/evaluation/results.json).
