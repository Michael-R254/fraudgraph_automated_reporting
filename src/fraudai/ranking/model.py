"""The four agreed rankings, and the list of claims for a person to review (decision 37)."""

import math
from dataclasses import replace
from typing import NamedTuple

import neo4j
import pandas as pd
from scipy.sparse import csr_array

from fraudai.graph.load import fingerprint
from fraudai.ingest.load import load
from fraudai.ranking.baseline import claim_details, fit, predict
from fraudai.ranking.quick_links import confirmed_share, connected
from fraudai.ranking.split import folds, read_answers
from fraudai.settings import Settings
from fraudai.signals import FLAGGED, Finding
from fraudai.signals.s1_confirmed import s1_confirmed
from fraudai.signals.s2_connections import read_counts, s2_connections
from fraudai.signals.s3_repeat import s3_repeat
from fraudai.signals.s4_amount import s4_amount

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


class Review(NamedTuple):
    """The review list for one dataset, and everything needed to explain it."""

    dataset: str
    data_fingerprint: str
    claims: pd.DataFrame
    checked: pd.Index  # the claims whose answers are known
    ranked: pd.DataFrame  # the new claims, from review_list
    signals: dict[str, dict[str, Finding]]
    inputs: pd.DataFrame  # what the model was given, for every claim
    pushes: pd.DataFrame  # how much each input raised or lowered each new claim's score


def read_s2(session: neo4j.Session, settings: Settings) -> dict[str, Finding]:
    counts = session.execute_read(read_counts)
    return s2_connections(
        counts, settings.s2_times_more, settings.s2_times_fewer, settings.s2_fewest_similar
    )


def review(session: neo4j.Session, kind: str, s2: dict[str, Finding], settings: Settings) -> Review:
    """Rank one practice group as if its claims had just arrived, using ranking 4."""
    dataset = f"{settings.development_seed}_{kind}"
    data = load(dataset)
    claims = data.claims
    if set(s2) != set(claims["ClaimID"]):
        raise RuntimeError("the graph does not hold the same claims as the files")
    answers = read_answers(settings.development_seed, kind, claims["ClaimID"], settings)
    # Only the first repeat is needed, and it is the same however many are made.
    first = replace(settings, cv_repeats=1)
    checked, new = folds(answers, claims.set_index("ClaimID")["IDPH"], first)[0][0]
    training = answers[checked]
    confirmed = set(training.index[training])

    details = claim_details(claims)
    table = connected(claims, data.links, ["Garage", "Broker", "Person"])
    inputs = details.join(s2_inputs(s2)).assign(
        from_training=confirmed_share(table, details.index, training)
    )
    model = fit(inputs.loc[checked], training)
    scores = pd.Series(model.predict_proba(inputs.loc[new])[:, 1], index=new)
    # The score comes from adding up weight x scaled input, so each part can be shown.
    pushes = pd.DataFrame(
        model[0].transform(inputs.loc[new]) * model[-1].coef_[0], new, inputs.columns
    )
    # Cover, fuel and police are words, spread over yes/no columns. Add each back together.
    words = {c: c.split("_")[0] for c in pushes if c.startswith(("Coverage_", "Fuel_", "Police_"))}
    pushes = pushes.rename(columns=words).T.groupby(level=0).sum().T

    signals = {
        "S1": session.execute_read(
            s1_confirmed, set(checked), confirmed, set(new), settings.s1_times_usual
        ),
        "S2": s2,
        "S3": s3_repeat(claims, settings.s3_years),
        "S4": s4_amount(claims, settings.s4_share_of_value),
    }
    ranked = review_list(scores, signals, settings.review_share)
    return Review(dataset, fingerprint(data), claims, checked, ranked, signals, inputs, pushes)
