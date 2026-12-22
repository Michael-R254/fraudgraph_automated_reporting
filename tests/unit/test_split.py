import pandas as pd
import pytest

from fraudai.ranking.split import answers_fingerprint, folds, read_answers
from fraudai.settings import load_settings

SETTINGS = load_settings()
IDS = pd.Index([f"C{n:03}" for n in range(300)], name="ClaimID")
ANSWERS = pd.Series([n % 10 == 0 for n in range(300)], index=IDS)
PEOPLE = pd.Series([f"P{n // 3}" for n in range(300)], index=IDS)  # three claims each


def test_no_policyholder_is_on_both_sides_and_every_claim_is_tested_once():
    repeats = folds(ANSWERS, PEOPLE, SETTINGS)
    assert [len(pairs) for pairs in repeats] == [5] * 10
    for pairs in repeats:
        for train, test in pairs:
            assert not set(PEOPLE[train]) & set(PEOPLE[test])
            assert 0.05 <= ANSWERS[test].mean() <= 0.15  # 10% overall
        assert sorted(claim for _, test in pairs for claim in test) == list(IDS)


def test_folds_repeat_exactly_whatever_the_row_order_and_differ_between_repeats():
    first = folds(ANSWERS, PEOPLE, SETTINGS)
    again = folds(ANSWERS[::-1], PEOPLE[::-1], SETTINGS)
    tests = [[list(test) for _, test in pairs] for pairs in first]
    assert tests == [[list(test) for _, test in pairs] for pairs in again]
    assert tests[0] != tests[1]


def test_the_final_pair_stays_sealed(tmp_path):
    with pytest.raises(PermissionError, match="sealed"):
        read_answers(SETTINGS.final_seed, "network", IDS, SETTINGS, tmp_path)
    # Asking for the final pair opens only the final pair.
    with pytest.raises(PermissionError, match="sealed"):
        read_answers(SETTINGS.development_seed, "network", IDS, SETTINGS, tmp_path, final=True)
    path = tmp_path / f"{SETTINGS.final_seed}_network_answers.csv"
    path.write_text("ClaimID,Fraud\nA,TRUE\nB,FALSE\n", encoding="utf-8")
    opened = read_answers(
        SETTINGS.final_seed, "network", pd.Series(["A", "B"]), SETTINGS, tmp_path, final=True
    )
    assert opened.to_dict() == {"A": True, "B": False}
    with pytest.raises(PermissionError, match="sealed"):
        answers_fingerprint(SETTINGS.final_seed, "network", SETTINGS, tmp_path)


@pytest.mark.parametrize(
    ("rows", "message"),
    [
        (["A,FALSE"], "exactly one answer"),  # B is missing
        (["A,FALSE", "B,TRUE", "B,FALSE"], "exactly one answer"),
        (["A,FALSE", "B,maybe"], "other than TRUE or FALSE"),
    ],
)
def test_bad_answers_are_refused(tmp_path, rows, message):
    path = tmp_path / f"{SETTINGS.development_seed}_network_answers.csv"
    path.write_text("\n".join(["ClaimID,Fraud", *rows]), encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        read_answers(
            SETTINGS.development_seed, "network", pd.Series(["A", "B"]), SETTINGS, tmp_path
        )
