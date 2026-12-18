"""Sets aside the held-out providers, and divides the rest into repeatable practice tests.

This is the only file that opens the fraud labels. Other code must ask development_labels(),
which never returns a held-out provider. Nothing here prints anything about the labels.

Run it:  uv run python -m fraudai.ranking.split
"""

from pathlib import Path

import pandas as pd
from sklearn.model_selection import RepeatedStratifiedKFold, train_test_split

from fraudai.settings import ROOT, Settings, load_settings

LABELS = ROOT / "data" / "labels"


def _read_labels(folder: Path) -> pd.Series:
    """True means labelled potentially fraudulent. Sorted, so file order cannot matter."""
    paths = list(folder.glob("Train-*.csv"))
    if len(paths) != 1:
        raise FileNotFoundError(f"expected one Train-*.csv in {folder}, found {len(paths)}")
    table = pd.read_csv(paths[0], dtype=str).set_index("Provider")["PotentialFraud"].sort_index()
    if table.index.hasnans or not table.index.is_unique:
        raise ValueError("a provider in the labels file is missing or repeated")
    if not table.isin(["Yes", "No"]).all():
        raise ValueError("the labels file has a value other than Yes or No")
    return table == "Yes"


def make_split(labels: pd.Series, settings: Settings) -> pd.Series:
    """Give each provider a group, keeping the same label balance in both."""
    labels = labels.sort_index()
    _, held_out = train_test_split(
        labels.index,
        test_size=settings.holdout_share,
        random_state=settings.random_seed,
        stratify=labels,
    )
    group = pd.Series("development", index=labels.index, name="group")
    group[held_out] = "held_out"
    return group


def save_split(folder: Path = LABELS, settings: Settings | None = None) -> pd.Series:
    """Write split.csv once. Refuse to replace it with a different split."""
    group = make_split(_read_labels(folder), settings or load_settings())
    path = folder / "split.csv"
    if path.exists():
        if not read_split(folder).equals(group):
            raise RuntimeError(f"{path.name} exists and differs. Changing it would spoil the test.")
    else:
        group.to_csv(path, lineterminator="\n")
    return group


def read_split(folder: Path = LABELS) -> pd.Series:
    return pd.read_csv(folder / "split.csv", dtype=str, index_col="Provider")["group"]


def development_labels(folder: Path = LABELS) -> pd.Series:
    """Labels for the development providers only."""
    group = read_split(folder)
    return _read_labels(folder).loc[group.index[group == "development"]]


def folds(labels: pd.Series, settings: Settings) -> list[tuple[pd.Index, pd.Index]]:
    """Pairs of (train on these, test on these). The same seed always gives the same pairs."""
    labels = labels.sort_index()
    splitter = RepeatedStratifiedKFold(
        n_splits=settings.cv_folds,
        n_repeats=settings.cv_repeats,
        random_state=settings.random_seed,
    )
    return [
        (labels.index[train], labels.index[test]) for train, test in splitter.split(labels, labels)
    ]


def main() -> None:
    for name, count in save_split().value_counts().items():
        print(f"{name}: {count:,} providers")


if __name__ == "__main__":
    main()
