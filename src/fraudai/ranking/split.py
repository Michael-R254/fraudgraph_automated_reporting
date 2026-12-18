"""Opens the development answers, and divides claims into repeatable practice tests.

This is the only file that opens the fraud answers. It refuses to open the sealed final pair.
"""

from pathlib import Path

import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

from fraudai.settings import ROOT, Settings

ANSWERS = ROOT / "data" / "labels" / "motor"


def read_answers(
    seed: int, kind: str, claim_ids: pd.Series, settings: Settings, folder: Path = ANSWERS
) -> pd.Series:
    """True means fraud in the simulated data. One answer per claim, in ClaimID order."""
    if seed != settings.development_seed:
        raise PermissionError(f"seed {seed} is not the development pair. Its answers stay sealed")
    path = folder / f"{seed}_{kind}_answers.csv"
    table = pd.read_csv(path, usecols=["ClaimID", "Fraud"], dtype=str)
    answers = table.set_index("ClaimID")["Fraud"].sort_index()
    if not answers.index.is_unique or set(answers.index) != set(claim_ids):
        raise ValueError(f"{path.name} does not have exactly one answer for each claim")
    if not answers.isin(["TRUE", "FALSE"]).all():
        raise ValueError(f"{path.name} has an answer other than TRUE or FALSE")
    return answers == "TRUE"


def folds(
    answers: pd.Series, policyholders: pd.Series, settings: Settings
) -> list[list[tuple[pd.Index, pd.Index]]]:
    """For each repeat, pairs of (train on these claims, test on these).

    All of a policyholder's claims are on the same side, and each test has a similar share of
    fraud. The same seed always gives the same pairs.
    """
    answers = answers.sort_index()
    groups = policyholders[answers.index]
    repeats = []
    for repeat in range(settings.cv_repeats):
        splitter = StratifiedGroupKFold(
            settings.cv_folds, shuffle=True, random_state=settings.random_seed + repeat
        )
        pairs = splitter.split(answers, answers, groups)
        repeats.append([(answers.index[train], answers.index[test]) for train, test in pairs])
    return repeats
