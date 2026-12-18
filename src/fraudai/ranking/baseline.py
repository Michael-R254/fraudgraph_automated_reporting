"""Scores the number to beat: ranking providers by how much they were paid.

Uses development providers only. Nothing is trained here.

Run it:  uv run python -m fraudai.ranking.baseline
"""

import math

import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

from fraudai.ingest.load import load
from fraudai.ranking.split import development_labels, folds
from fraudai.settings import load_settings

STARTING_GROUPS = 5
FEWEST_LABELLED = 30


def find_size_groups(claim_counts: pd.Series, labels: pd.Series) -> list[int]:
    """Upper limits of the size groups. The last group has no upper limit.

    Start with five equal groups by claim count. From the smallest up, join a group to its
    larger neighbour until it has enough labelled providers to measure.
    """
    shares = [n / STARTING_GROUPS for n in range(1, STARTING_GROUPS)]
    limits = sorted({int(limit) for limit in claim_counts.quantile(shares)})
    kept, lower = [], 0
    for limit in limits:
        if labels[(claim_counts > lower) & (claim_counts <= limit)].sum() >= FEWEST_LABELLED:
            kept.append(limit)
            lower = limit
    # If the last group is too small, join it to the one before.
    while kept and labels[claim_counts > kept[-1]].sum() < FEWEST_LABELLED:
        kept.pop()
    return kept


def size_group(claim_counts: pd.Series, limits: tuple[int, ...]) -> pd.Series:
    """Name each provider's group, such as '1 to 20 claims'."""
    edges = [0, *limits, math.inf]
    names = [f"{low + 1} to {high} claims" for low, high in zip(edges, limits, strict=False)]
    return pd.cut(claim_counts, edges, labels=[*names, f"over {edges[-2]} claims"])


def measure(labels: pd.Series, score: pd.Series) -> dict[str, float]:
    """How well a score puts labelled providers first. Ties are broken by provider ID."""
    score = score[labels.index]
    order = score.sort_index().sort_values(ascending=False, kind="stable").index
    top = order[: math.ceil(len(order) / 10)]
    return {
        "PR-AUC": average_precision_score(labels, score),
        "ROC-AUC": roc_auc_score(labels, score),
        "found in top 10%": labels[top].sum() / labels.sum(),
    }


def evaluate(labels: pd.Series, score: pd.Series, tests: list[pd.Index]) -> pd.DataFrame:
    """The score on everyone, and its spread (standard deviation) over the practice tests."""
    results = []
    for test in tests:
        answers = labels[labels.index.isin(test)]
        if answers.nunique() == 2:  # a test needs both kinds of provider
            results.append(measure(answers, score))
    table = pd.DataFrame({"all": measure(labels, score), "spread": pd.DataFrame(results).std()})
    table.attrs["tests used"] = len(results)
    return table


def main() -> None:
    settings = load_settings()
    claims = load().claims
    labels = development_labels()
    by_provider = claims.groupby("Provider")
    counts = by_provider.size()[labels.index]
    scores = {
        "total reimbursement": by_provider["InscClaimAmtReimbursed"].sum()[labels.index],
        "number of claims": counts,
    }
    limits = find_size_groups(counts, labels)
    print(f"Size group limits from the rule: {limits}")
    print(f"Size group limits in settings:   {list(settings.size_group_limits)}")

    tests = [test for _, test in folds(labels, settings)]
    groups = size_group(counts, settings.size_group_limits)
    parts = {"all sizes": labels} | {name: labels[groups == name] for name in groups.cat.categories}
    for name, part in parts.items():
        print(f"\n{name}: {len(part):,} providers, {part.sum()} labelled ({part.mean():.1%})")
        for score_name, score in scores.items():
            table = evaluate(part, score, tests)
            cells = [f"{m} {r['all']:.3f} (spread {r['spread']:.3f})" for m, r in table.iterrows()]
            print(f"  {score_name}: {', '.join(cells)}, {table.attrs['tests used']} tests")


if __name__ == "__main__":
    main()
