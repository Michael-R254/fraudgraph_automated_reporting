"""Scores the numbers to beat: ranking by claim amount alone, and by claim details.

The 14 claim details and the model were agreed before any score: decision 28.

Run it:  uv run python -m fraudai.ranking.baseline
"""

import math

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from fraudai.ingest.load import load
from fraudai.ranking.split import folds, read_answers
from fraudai.settings import load_settings


def claim_details(claims: pd.DataFrame) -> pd.DataFrame:
    """The 14 agreed inputs for each claim. Words become yes/no columns."""
    claims = claims.set_index("ClaimID")
    details = claims[
        ["ClaimAgeOrig", "ClaimDate", "NrContractsPH", "BonusMalus", "AgeCar", "nPersons"]
    ].astype(float)
    # Logs stop a few very large amounts from dominating the weights.
    details["log_amount"] = np.log1p(claims["ClaimAmountOrig"])
    details["log_car_value"] = np.log1p(claims["ValueCar"])
    details["amount_over_car_value"] = claims["ClaimAmountOrig"] / claims["ValueCar"]
    # Looks back only: the first claim on a policy never counts as a repeat.
    in_order = claims.sort_values("ClaimDate", kind="stable")
    gap = in_order.groupby("ContractID")["ClaimDate"].diff()
    details["earlier_claim_within_a_year"] = (gap <= 1).astype(float)
    details["has_broker"] = claims["Broker"].notna().astype(float)
    words = pd.get_dummies(claims[["Police", "Coverage", "Fuel"]], drop_first=True, dtype=float)
    return details.join(words)


def fit(inputs: pd.DataFrame, answers: pd.Series):
    """Learn a weight for each input. Inputs are first put on the same scale."""
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
    return model.fit(inputs, answers)


def predict(
    features: pd.DataFrame, answers: pd.Series, repeats: list, from_training=None
) -> list[pd.Series]:
    """One score per claim for each repeat, always from a model that never saw that claim.

    from_training makes one more input from the training answers alone, for each practice test.
    """
    scores = []
    for pairs in repeats:
        parts = []
        for train, test in pairs:
            inputs = features
            if from_training:
                inputs = features.assign(from_training=from_training(answers[train]))
            model = fit(inputs.loc[train], answers[train])
            parts.append(pd.Series(model.predict_proba(inputs.loc[test])[:, 1], index=test))
        scores.append(pd.concat(parts)[answers.index])
    return scores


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


def evaluate(answers: pd.Series, scores: list[pd.Series], repeats: list) -> pd.DataFrame:
    """Average over the repeats, and the spread (standard deviation) over every practice test."""
    whole = [measure(answers, score) for score in scores]
    each_test = [
        measure(answers[test], score)
        for score, pairs in zip(scores, repeats, strict=True)
        for _, test in pairs
    ]
    return pd.DataFrame(
        {"average": pd.DataFrame(whole).mean(), "spread": pd.DataFrame(each_test).std()}
    )


def main() -> None:
    settings = load_settings()
    seed = settings.development_seed
    print("All data is simulated. Spread is over every practice test.")
    for kind in ("network", "no_network"):
        claims = load(f"{seed}_{kind}").claims
        answers = read_answers(seed, kind, claims["ClaimID"], settings)
        by_id = claims.set_index("ClaimID")
        repeats = folds(answers, by_id["IDPH"], settings)
        rankings = {
            "claim amount alone": [by_id["ClaimAmountOrig"]] * len(repeats),
            "claim details": predict(claim_details(claims), answers, repeats),
        }
        print(f"\n{kind}: {len(answers):,} claims, {answers.sum()} fraud ({answers.mean():.1%})")
        for name, scores in rankings.items():
            table = evaluate(answers, scores, repeats)
            cells = [f"{m} {r.average:.3f} (spread {r.spread:.3f})" for m, r in table.iterrows()]
            print(f"  {name}: {', '.join(cells)}")


if __name__ == "__main__":
    main()
