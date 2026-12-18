import pandas as pd
import pytest

from fraudai.ranking.baseline import evaluate, find_size_groups, measure, size_group


def test_equal_groups_are_kept_when_each_has_enough_labelled():
    counts = pd.Series(range(1, 501))
    labels = pd.Series([n % 2 == 0 for n in range(500)])
    assert find_size_groups(counts, labels) == [100, 200, 300, 400]


def test_small_groups_join_their_larger_neighbour():
    counts = pd.Series(range(1, 501))
    labels = counts.between(181, 300)  # 0, 20, 100, 0 and 0 labelled
    # 1 to 300 is the first group with 30. Nothing is left above it, so it takes everyone.
    assert find_size_groups(counts, labels) == []


def test_every_group_has_enough_labelled():
    counts = pd.Series(range(1, 501))
    labels = counts > 350  # 0, 0, 0, 50 and 100 labelled
    assert find_size_groups(counts, labels) == [400]


def test_providers_are_put_in_the_right_group():
    counts = pd.Series({"A": 1, "B": 21, "C": 22, "D": 9_000})
    assert size_group(counts, (21, 46)).astype(str).to_dict() == {
        "A": "1 to 21 claims",
        "B": "1 to 21 claims",
        "C": "22 to 46 claims",
        "D": "over 46 claims",
    }


def test_measures_match_a_hand_worked_example():
    # Ranked: A yes, B no, C yes, then 17 others. PR-AUC = (1/1 + 2/3) / 2.
    # ROC-AUC = 35 of 36 yes/no pairs in the right order. Top 10% is A and B: 1 of 2 found.
    names = [chr(65 + n) for n in range(20)]
    labels = pd.Series([n in "AC" for n in names], index=names)
    score = pd.Series(range(20, 0, -1), index=names)
    assert measure(labels, score) == pytest.approx(
        {"PR-AUC": 5 / 6, "ROC-AUC": 35 / 36, "found in top 10%": 0.5}
    )


def test_tests_without_both_kinds_of_provider_are_not_used():
    labels = pd.Series([True, False, False, True], index=list("ABCD"))
    score = pd.Series([4, 3, 2, 1], index=list("ABCD"))
    tests = [pd.Index(["A", "B"]), pd.Index(["C", "D"]), pd.Index(["B", "C"])]
    table = evaluate(labels, score, tests)
    assert table.attrs["tests used"] == 2
    assert table.loc["ROC-AUC", "spread"] == pytest.approx(0.5**0.5)  # scores of 1 and 0
