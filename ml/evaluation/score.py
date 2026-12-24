import numpy as np
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    confusion_matrix,
)


def evaluate(y, p, classification):
    if classification:
        labels = p >= 0.5
        return dict(
            precision=precision_score(y, labels, zero_division=0),
            recall=recall_score(y, labels),
            f1=f1_score(y, labels),
            auc=roc_auc_score(y, p),
            matrix=confusion_matrix(y, labels).tolist(),
        )
    return dict(
        mae=mean_absolute_error(y, p),
        rmse=float(np.sqrt(mean_squared_error(y, p))),
        r2=r2_score(y, p),
    )
