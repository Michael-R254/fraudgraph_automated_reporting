import pytest

from fraudai.signals.s1_confirmed import judge, s1_confirmed

CASE = {"claim": "C2", "through": [{"kind": "Garage", "id": "Garage 1"}]}


@pytest.mark.parametrize(
    ("checked", "confirmed", "usual", "status", "score"),
    [
        (20, 3, 0.05, "flagged", 0.15),  # exactly 3 times the usual rate
        (20, 2, 0.05, "nothing found", 0.1),
        (20, 0, 0.05, "nothing found", 0),
        (20, 0, 0.0, "nothing found", 0),  # no confirmed cases anywhere
        (0, 0, 0.05, "could not check", None),
    ],
)
def test_the_three_results(checked, confirmed, usual, status, score):
    finding = judge(checked, [CASE] * confirmed, usual, 3)
    assert (finding.status, finding.score) == (status, score)


def test_the_reason_gives_the_figures_and_never_accuses():
    finding = judge(31, [CASE], 0.05, 3)
    assert finding.reason == (
        "1 of 31 checked claims connected to this one (3%) is confirmed in the simulated data. "
        "The usual rate is 5%. This is below the cut-off of 3 times the usual rate."
    )
    for finding in (judge(31, [CASE] * 9, 0.05, 3), judge(0, [], 0.05, 3)):
        assert "fraud" not in finding.reason.lower()
        assert "guilty" not in finding.reason.lower()


def test_hidden_answers_are_refused():
    with pytest.raises(ValueError, match="being tested"):
        s1_confirmed(None, {"A", "B"}, {"A"}, hidden={"B"}, times_usual=3)
    with pytest.raises(ValueError, match="also be in the checked list"):
        s1_confirmed(None, {"A"}, {"B"}, hidden=set(), times_usual=3)
