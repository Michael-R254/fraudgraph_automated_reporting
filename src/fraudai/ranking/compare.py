"""Compares the four rankings on both datasets, and writes the list for review.

The databases must be running, with the graph loaded.

Run it:  uv run python -m fraudai.ranking.compare
"""

import pandas as pd

from fraudai.db import connect_neo4j
from fraudai.ingest.load import load
from fraudai.ranking.baseline import claim_details, evaluate, measure
from fraudai.ranking.model import DETAILS, WITH_S1, WITH_S2, rank_all, review_list, s2_inputs
from fraudai.ranking.quick_links import connected, decide
from fraudai.ranking.split import folds, read_answers
from fraudai.settings import ROOT, load_settings
from fraudai.signals.s1_confirmed import s1_confirmed
from fraudai.signals.s2_connections import read_counts, s2_connections
from fraudai.signals.s3_repeat import s3_repeat
from fraudai.signals.s4_amount import s4_amount

OUTPUT = ROOT / "data" / "processed"


def main() -> None:
    settings = load_settings()
    seed = settings.development_seed
    results, gains = [], {}
    print("All data is simulated. Spread is over every practice test.")
    with connect_neo4j() as driver, driver.session() as session:
        s2 = s2_connections(
            session.execute_read(read_counts),
            settings.s2_times_more,
            settings.s2_times_fewer,
            settings.s2_fewest_similar,
        )
        for kind in ("network", "no_network"):
            data = load(f"{seed}_{kind}")
            claims = data.claims
            if set(s2) != set(claims["ClaimID"]):
                raise RuntimeError("the graph does not hold the same claims as the files")
            answers = read_answers(seed, kind, claims["ClaimID"], settings)
            by_id = claims.set_index("ClaimID")
            repeats = folds(answers, by_id["IDPH"], settings)
            rankings = rank_all(
                by_id["ClaimAmountOrig"],
                claim_details(claims),
                s2_inputs(s2),
                connected(claims, data.links, ["Garage", "Broker", "Person"]),
                answers,
                repeats,
            )

            print(
                f"\n{kind}: {len(answers):,} claims, {answers.sum()} fraud ({answers.mean():.1%})"
            )
            pr_auc = {}
            for name, scores in rankings.items():
                table = evaluate(answers, scores, repeats)
                cells = [f"{m} {r.average:.3f} ({r.spread:.3f})" for m, r in table.iterrows()]
                print(f"  {name}: {', '.join(cells)}")
                results += [
                    {"dataset": kind, "ranking": name, "measure": m, **r}
                    for m, r in table.iterrows()
                ]
                pr_auc[name] = pd.Series([measure(answers, s)["PR-AUC"] for s in scores])
            for name in (WITH_S2, WITH_S1):
                gain = pr_auc[name] - pr_auc[DETAILS]
                better = f"{(gain > 0).sum()} of {len(gain)}"
                print(f"  PR-AUC gain of {name}: {gain.mean():+.4f}, above zero in {better}")
            gains[kind] = gain  # the last one, ranking 4

            # One practice group plays the part of newly arrived claims.
            checked, new = repeats[0][0]
            training = answers[checked]
            confirmed = set(training.index[training])
            signals = {
                "S1": session.execute_read(
                    s1_confirmed, set(checked), confirmed, set(new), settings.s1_times_usual
                ),
                "S2": s2,
                "S3": s3_repeat(claims, settings.s3_years),
                "S4": s4_amount(claims, settings.s4_share_of_value),
            }
            ranked = review_list(rankings[WITH_S1][0][new], signals, settings.review_share)
            ranked.to_csv(OUTPUT / f"review_list_{seed}_{kind}.csv", index=False)
            top = ranked[ranked["for_review"]]
            print(
                f"  Review list: {len(top)} of {len(new):,} new claims. "
                f"{answers[top['ClaimID']].sum()} of the {answers[new].sum()} fraud cases are on it. "
                f"{(top['signals_flagged'] == 0).sum()} claims on it have no signal flagged."
            )
    pd.DataFrame(results).to_csv(OUTPUT / "comparison.csv", index=False)
    print(f"\nThe stage 2 rule, for ranking 4: {decide(gains['network'], gains['no_network'])}")


if __name__ == "__main__":
    main()
