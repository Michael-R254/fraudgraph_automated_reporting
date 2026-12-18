"""The stage 2 test: does sharing between providers add anything beyond billing volume?

The comparison and the decision rule were fixed before any result was seen.
See decisions 13, 16 and 18 in docs/decision-log.md.

Run it:  uv run python -m fraudai.ranking.quick_sharing
"""

import numpy as np
import pandas as pd
from scipy.sparse import csr_array
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from fraudai.ingest.load import load
from fraudai.ingest.profile import patient_links, physician_links
from fraudai.ranking.baseline import size_group
from fraudai.ranking.split import development_labels, folds
from fraudai.settings import load_settings

SHUFFLES = 99
WARM_UP = 20  # rounds of swapping before the first shuffle is used
ROUNDS = 5  # rounds of swapping between one shuffle and the next
VOLUME = ["paid", "claims", "patients"]
SHARING = ["most_shared_patients", "patients_elsewhere", "physician_links", "physicians_elsewhere"]


def shared_counts(providers: np.ndarray, others: np.ndarray, size: int) -> csr_array:
    """A providers-by-providers table of how many patients (or physicians) each pair shares."""
    table = csr_array(
        (np.ones(len(providers), dtype=np.int32), (providers, others)),
        shape=(size, others.max(initial=-1) + 1),
    )
    table.sum_duplicates()
    table.data[:] = 1  # the same pair twice still counts once
    shared = csr_array(table @ table.T)
    shared.setdiag(0)  # a provider does not share with itself
    shared.eliminate_zeros()
    return shared


def make_features(claims: pd.DataFrame) -> pd.DataFrame:
    """Volume and sharing measures for every provider. Fraud labels are not used."""
    by_provider = claims.groupby("Provider")
    table = pd.DataFrame(
        {
            "paid": by_provider["InscClaimAmtReimbursed"].sum(),
            "claims": by_provider.size(),
            "patients": by_provider["BeneID"].nunique(),
        }
    )
    for links, count_name, share_name in (
        (patient_links(claims), "most_shared_patients", "patients_elsewhere"),
        (physician_links(claims), "physician_links", "physicians_elsewhere"),
    ):
        shared = shared_counts(
            table.index.get_indexer(links["Provider"]), links["link"].factorize()[0], len(table)
        )
        if count_name == "physician_links":
            table[count_name] = np.diff(shared.indptr)  # how many providers
        else:
            table[count_name] = shared.max(axis=1).toarray().ravel()  # most with any one
        elsewhere = links.groupby("link")["Provider"].transform("size") > 1
        table[share_name] = elsewhere.groupby(links["Provider"]).mean()
    return table.fillna({"physicians_elsewhere": 0.0})  # no physician recorded, so none shared


def _is_repeated(keys: np.ndarray) -> np.ndarray:
    order = np.argsort(keys)
    same = keys[order][1:] == keys[order][:-1]
    repeated = np.zeros(len(keys), dtype=bool)
    repeated[order[1:][same]] = repeated[order[:-1][same]] = True
    return repeated


def swap_round(
    provider: np.ndarray, patient: np.ndarray, county: np.ndarray, rng: np.random.Generator
) -> np.ndarray:
    """Pair up links at random within each county and swap their providers.

    A swap is undone if it would give a patient the same provider twice. So every provider keeps
    its exact number of patients, and every patient keeps its exact number of providers.
    """
    order = np.argsort(county + rng.random(len(county)))[rng.integers(2) :]
    pairs = order[: len(order) // 2 * 2].reshape(-1, 2)
    pairs = pairs[county[pairs[:, 0]] == county[pairs[:, 1]]]
    swapped = provider.copy()
    swapped[pairs] = provider[pairs[:, ::-1]]
    size = provider.max() + 1
    while len(pairs):
        bad = _is_repeated(patient * size + swapped)[pairs].any(axis=1)
        if not bad.any():
            break
        swapped[pairs[bad]] = provider[pairs[bad]]
        pairs = pairs[~bad]
    return swapped


def unusual_sharing(claims: pd.DataFrame, patients: pd.DataFrame, seed: int) -> pd.Series:
    """True where a provider shares more patients with one other than in all 99 shuffles.

    Each shuffle swaps patients between providers, but only within the patient's own county.
    """
    links = patient_links(claims).merge(
        patients[["BeneID", "State", "County"]], left_on="link", right_on="BeneID"
    )
    provider, names = links["Provider"].factorize(sort=True)
    patient = links["link"].factorize()[0]
    county = links.groupby(["State", "County"]).ngroup().to_numpy()

    def most_shared(who: np.ndarray) -> np.ndarray:
        return shared_counts(who, patient, len(names)).max(axis=1).toarray().ravel()

    rng = np.random.default_rng(seed)
    highest = np.zeros(len(names), dtype=np.int64)
    shuffled = provider
    for number in range(SHUFFLES):
        for _ in range(ROUNDS if number else WARM_UP):
            shuffled = swap_round(shuffled, patient, county, rng)
        highest = np.maximum(highest, most_shared(shuffled))
    return pd.Series(most_shared(provider) > highest, index=names)


def predict(features: pd.DataFrame, labels: pd.Series, pairs: list) -> list[pd.Series]:
    """One score per provider for each repeat, always from a model that never saw it."""
    parts = []
    for train, test in pairs:
        model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
        model.fit(features.loc[train], labels[train])
        parts.append(pd.Series(model.predict_proba(features.loc[test])[:, 1], index=test))
    per_repeat = len(pairs) // round(sum(map(len, parts)) / len(labels))
    return [
        pd.concat(parts[start : start + per_repeat])[labels.index]
        for start in range(0, len(parts), per_repeat)
    ]


def pr_auc_table(labels: pd.Series, scores: list[pd.Series], groups: pd.Series) -> pd.DataFrame:
    """PR-AUC for each repeat (rows), overall and in each size group (columns)."""
    parts = {"all sizes": labels} | {g: labels[groups == g] for g in groups.cat.categories}
    return pd.DataFrame(
        [{n: average_precision_score(y, s[y.index]) for n, y in parts.items()} for s in scores]
    )


def decide(repeats_won: int, unusual_share: float, billing_roc_auc: float) -> str:
    """The rule approved in ROADMAP.md before any result was seen."""
    if unusual_share < 0.05 or billing_roc_auc < 0.60:
        return "stop and rethink"
    return "continue" if repeats_won >= 8 else "change direction"


def main() -> None:
    settings, data, labels = load_settings(), load(), development_labels()
    features = make_features(data.claims)
    ready = features.loc[labels.index].copy()
    # Logs stop a few very large providers from dominating the weights.
    counts = [*VOLUME, "most_shared_patients", "physician_links"]
    ready[counts] = np.log1p(ready[counts])
    groups = size_group(features.loc[labels.index, "claims"], settings.size_group_limits)
    pairs = folds(labels, settings)

    volume = pr_auc_table(labels, predict(ready[VOLUME], labels, pairs), groups)
    both = pr_auc_table(labels, predict(ready[VOLUME + SHARING], labels, pairs), groups)
    gain = both - volume
    print("PR-AUC, average of 10 repeats (spread between repeats)")
    for name in gain:
        print(
            f"  {name}: volume {volume[name].mean():.3f} ({volume[name].std():.3f}), "
            f"with sharing {both[name].mean():.3f} ({both[name].std():.3f}), "
            f"gain {gain[name].mean():+.3f}, better in {(gain[name] > 0).sum()} of {len(gain)}"
        )
    size_matched = gain.drop(columns="all sizes").mean(axis=1)
    won = int((size_matched > 0).sum())
    print("\nGain averaged over the size groups, for each repeat:")
    print("  " + ", ".join(f"{value:+.4f}" for value in size_matched))
    print(f"  Average {size_matched.mean():+.4f}, above zero in {won} of {len(size_matched)}")

    unusual = unusual_sharing(data.claims, data.patients, settings.random_seed)
    print(f"\nShare more patients than their size predicts: {unusual.mean():.1%} of providers")
    billing = roc_auc_score(labels, features.loc[labels.index, "paid"])
    print(f"Billing alone: ROC-AUC {billing:.3f}")
    print(f"\nThe rule says: {decide(won, unusual.mean(), billing).upper()}")


if __name__ == "__main__":
    main()
