"""Opens the development answers, and divides claims into repeatable practice tests.

This is the only file that opens the fraud answers. It opens the sealed final pair only when
asked for it, which only ranking/final_test.py does (decision 48).
"""

import hashlib
from pathlib import Path

import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

from fraudai.settings import ROOT, Settings

ANSWERS = ROOT / "data" / "labels" / "motor"
ANSWER = "Fraud"  # the column that says whether the simulator made a claim fraud


def _answers_file(
    seed: int, kind: str, settings: Settings, folder: Path, final: bool = False
) -> Path:
    if seed != (settings.final_seed if final else settings.development_seed):
        raise PermissionError(f"seed {seed} is not the pair asked for. Its answers stay sealed")
    return folder / f"{seed}_{kind}_answers.csv"


def answers_fingerprint(seed: int, kind: str, settings: Settings, folder: Path = ANSWERS) -> str:
    """A short code that changes if the answers file does. It does not reveal any answer."""
    return hashlib.sha256(_answers_file(seed, kind, settings, folder).read_bytes()).hexdigest()


def read_answers(
    seed: int,
    kind: str,
    claim_ids: pd.Series,
    settings: Settings,
    folder: Path = ANSWERS,
    final: bool = False,
) -> pd.Series:
    """True means fraud in the simulated data. One answer per claim, in ClaimID order."""
    path = _answers_file(seed, kind, settings, folder, final)
    table = pd.read_csv(path, usecols=["ClaimID", ANSWER], dtype=str)
    answers = table.set_index("ClaimID")[ANSWER].sort_index()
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
