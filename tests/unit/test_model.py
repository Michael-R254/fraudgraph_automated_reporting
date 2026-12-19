import pandas as pd

from fraudai.ranking.model import review_list, s2_inputs
from fraudai.signals import COULD_NOT_CHECK, FLAGGED, NOTHING_FOUND, Finding


def finding(status=NOTHING_FOUND, score=1.0, people=0):
    return Finding(status, score, "", {"through_people": [{}] * people})


def test_above_and_below_usual_are_separate_inputs():
    found = {
        "high": finding(score=1.5, people=2),
        "low": finding(score=0.25),
        "unknown": finding(COULD_NOT_CHECK, None),
    }
    inputs = s2_inputs(found)
    assert list(inputs.loc["high"]) == [0.5, 0, 2]
    assert list(inputs.loc["low"]) == [0, 0.75, 0]
    assert list(inputs.loc["unknown"]) == [0, 0, 0]


def test_the_review_list_is_the_same_whatever_the_row_order():
    scores = pd.Series({"C": 0.5, "A": 0.5, "B": 0.9, "D": 0.1})
    signals = {
        "S1": {c: finding(FLAGGED if c == "D" else COULD_NOT_CHECK) for c in "ABCD"},
        "S2": {c: finding(FLAGGED if c in "BD" else NOTHING_FOUND) for c in "ABCD"},
    }
    ranked = review_list(scores, signals, 0.3)
    assert list(ranked["ClaimID"]) == ["B", "A", "C", "D"]  # A and C tie, so they go by ID
    assert list(ranked["for_review"]) == [True, True, False, False]  # 1.2 rounds up to 2
    assert list(ranked["signals_flagged"]) == [1, 0, 0, 2]
    assert list(ranked["S1"])[:2] == [COULD_NOT_CHECK] * 2
    pd.testing.assert_frame_equal(ranked, review_list(scores[::-1], signals, 0.3))
