# Train the local models

From the repository root run `backend/.venv/Scripts/python.exe ml/train_all.py`. Initialize the demo first. Data comes from SQLite. The script writes joblib artifacts under artifacts, a comparison file under evaluation, and database metadata. Restore the prior current.txt pointer to roll back the active model. Keep artifacts local. Read [model assumptions](../docs/ML_DOCUMENTATION.md) and [the evaluation](../docs/MODEL_EVALUATION.md).
