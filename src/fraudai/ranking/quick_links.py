"""The stage 2 test: do connections between claims add anything beyond claim details?

The measures were agreed before any result (decision 29), and so was the rule (decision 22).

Run it:  uv run python -m fraudai.ranking.quick_links
"""

import numpy as np
import pandas as pd
from scipy.sparse import csr_array

from fraudai.ingest.load import load
from fraudai.ranking.baseline import claim_details, evaluate, measure, predict
from fraudai.ranking.split import folds, read_answers
from fraudai.settings import load_settings


def connected(claims: pd.DataFrame, links: pd.DataFrame, kinds: list[str]) -> csr_array:
    """A claims-by-claims table: 1 where two claims share a party of these kinds.

    A claim is never connected to itself, or to another claim by the same policyholder.
    """
    links = links[links["party_type"].isin(kinds)]
    rows = pd.Index(claims["ClaimID"]).get_indexer(links["ClaimID"])
    parties = links.groupby(["party_type", "party"]).ngroup().to_numpy()
    size = len(claims)
    has_party = csr_array(
        (np.ones(len(links)), (rows, parties)), shape=(size, parties.max(initial=-1) + 1)
    )
    pairs = (has_party @ has_party.T).tocoo()
    person = claims["IDPH"].to_numpy()
    keep = person[pairs.row] != person[pairs.col]  # also drops each claim's link to itself
    row, col = pairs.row[keep], pairs.col[keep]
    return csr_array((np.ones(len(row)), (row, col)), shape=(size, size))


def confirmed_share(table: csr_array, claim_ids: pd.Index, training: pd.Series) -> pd.Series:
    """Share of each claim's connected training claims that are confirmed as fraud.

    Claims outside `training` are never counted, whatever their answer. With no connected
    training claims this could not be checked, so it is the training average, not zero.
    """
    known = claim_ids.isin(training.index).astype(float)
    fraud = training.reindex(claim_ids, fill_value=False).to_numpy(dtype=float)
    count = pd.Series(table @ known, index=claim_ids)
    return (pd.Series(table @ fraud, index=claim_ids) / count).fillna(training.mean())


def decide(network_gain: pd.Series, no_network_gain: pd.Series) -> str:
    """The rule approved in ROADMAP.md before any result was seen."""
    if no_network_gain.mean() >= 0.01:
        return "find the fault"
    if network_gain.mean() >= 0.03 and (network_gain > 0).sum() >= 8:
        return "continue"
    return "stop and rethink"


def main() -> None:
    settings = load_settings()
    seed = settings.development_seed
    print("All data is simulated. Spread is over every practice test.")
    gains = {}
    for kind in ("network", "no_network"):
        data = load(f"{seed}_{kind}")
        claims, ids = data.claims, pd.Index(data.claims["ClaimID"])
        answers = read_answers(seed, kind, claims["ClaimID"], settings)
        repeats = folds(answers, claims.set_index("ClaimID")["IDPH"], settings)

        anything = connected(claims, data.links, ["Garage", "Broker", "Person"])
        through_person = connected(claims, data.links, ["Person"])
        details = claim_details(claims)
        counts = details.assign(
            connected_claims=pd.Series(anything.sum(axis=1), index=ids),
            connected_through_person=pd.Series(through_person.sum(axis=1), index=ids),
        )

        def share(training, table=anything, ids=ids):
            return confirmed_share(table, ids, training)

        rankings = {
            "claim details": predict(details, answers, repeats),
            "+ connected claims": predict(counts, answers, repeats),
            "+ confirmed share": predict(counts, answers, repeats, share),
        }
        print(f"\n{kind}: {len(answers):,} claims, {answers.sum()} fraud ({answers.mean():.1%})")
        pr_auc = {}
        for name, scores in rankings.items():
            table = evaluate(answers, scores, repeats)
            cells = [f"{m} {r.average:.3f} (spread {r.spread:.3f})" for m, r in table.iterrows()]
            print(f"  {name}: {', '.join(cells)}")
            pr_auc[name] = pd.Series([measure(answers, s)["PR-AUC"] for s in scores])
        for name in list(rankings)[1:]:
            gain = pr_auc[name] - pr_auc["claim details"]
            each = ", ".join(f"{g:+.4f}" for g in gain)
            print(
                f"  Gain, {name}: {gain.mean():+.4f}, above zero in {(gain > 0).sum()} of {len(gain)}"
            )
            print(f"    Each repeat: {each}")
        gains[kind] = gain  # the last one, with all three measures
    print(f"\nThe rule says: {decide(gains['network'], gains['no_network']).upper()}")


if __name__ == "__main__":
    main()
