import pandas as pd
import pytest

from fraudai.ranking.baseline import measure


def test_measures_match_a_hand_worked_example():
    # Ranked: A yes, B no, C yes, then 17 others. PR-AUC = (1/1 + 2/3) / 2.
    # ROC-AUC = 35 of 36 yes/no pairs in the right order. Top 10% is A and B: 1 of 2 found.
    names = [chr(65 + n) for n in range(20)]
    labels = pd.Series([n in "AC" for n in names], index=names)
    score = pd.Series(range(20, 0, -1), index=names)
    assert measure(labels, score) == pytest.approx(
        {"PR-AUC": 5 / 6, "ROC-AUC": 35 / 36, "found in top 10%": 0.5}
    )
