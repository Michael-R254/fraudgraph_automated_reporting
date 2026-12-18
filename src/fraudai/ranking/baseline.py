"""Measures how well a score puts fraud first. The motor baselines are added in task 2.3."""

import math

import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score


def measure(labels: pd.Series, score: pd.Series) -> dict[str, float]:
    """How well a score puts labelled cases first. Ties are broken by ID."""
    score = score[labels.index]
    order = score.sort_index().sort_values(ascending=False, kind="stable").index
    top = order[: math.ceil(len(order) / 10)]
    return {
        "PR-AUC": average_precision_score(labels, score),
        "ROC-AUC": roc_auc_score(labels, score),
        "found in top 10%": labels[top].sum() / labels.sum(),
    }
