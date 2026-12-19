"""The four agreed rankings, and the list of claims for a person to review (decision 37)."""

import math

import pandas as pd
from scipy.sparse import csr_array

from fraudai.ranking.baseline import predict
from fraudai.ranking.quick_links import confirmed_share
from fraudai.signals import FLAGGED, Finding

AMOUNT, DETAILS, WITH_S2, WITH_S1 = "1 amount", "2 details", "3 details + S2", "4 details + S2 + S1"


def s2_inputs(found: dict[str, Finding]) -> pd.DataFrame:
    """Three inputs per claim. Splitting above from below lets the model treat both as risky."""
    # A claim that could not be checked is treated as usual here. The report still says so.
    ratio = pd.Series({claim: 1.0 if f.score is None else f.score for claim, f in found.items()})
    return pd.DataFrame(
        {
            "connections_above_usual": (ratio - 1).clip(lower=0),
            "connections_below_usual": (1 - ratio).clip(lower=0),
            "connected_through_people": {
                claim: float(len(f.evidence["through_people"])) for claim, f in found.items()
            },
        }
    )


def rank_all(
    amount: pd.Series,
    details: pd.DataFrame,
    connections: pd.DataFrame,
    table: csr_array,
    answers: pd.Series,
    repeats: list,
) -> dict[str, list[pd.Series]]:
    """Scores for each ranking, one set per repeat. `table` is in the same order as `details`."""

    def share(training):
        return confirmed_share(table, details.index, training)

    both = details.join(connections)
    return {
        AMOUNT: [amount] * len(repeats),
        DETAILS: predict(details, answers, repeats),
        WITH_S2: predict(both, answers, repeats),
        WITH_S1: predict(both, answers, repeats, share),
    }


def review_list(
    scores: pd.Series, signals: dict[str, dict[str, Finding]], review_share: float
) -> pd.DataFrame:
    """New claims in order, highest score first. The top share goes to a person."""
    order = scores.sort_index().sort_values(ascending=False, kind="stable")  # ties go by ID
    rows = pd.DataFrame({"ClaimID": order.index, "score": order.to_numpy()})
    rows.insert(0, "rank", range(1, len(rows) + 1))
    rows["for_review"] = rows["rank"] <= math.ceil(len(rows) * review_share)
    for name, found in signals.items():
        rows[name] = [found[claim].status for claim in order.index]
    rows["signals_flagged"] = (rows[list(signals)] == FLAGGED).sum(axis=1)
    return rows
