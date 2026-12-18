import pandas as pd
import pytest

from fraudai.ranking.quick_links import confirmed_share, connected, decide

# A and B share a garage and a person. A and C share only a broker. D is A's other claim, at the
# same garage. E shares nothing. "X" is both a person and a garage, which must not connect them.
CLAIMS = pd.DataFrame({"ClaimID": list("ABCDE"), "IDPH": ["1", "2", "3", "1", "4"]})
LINKS = pd.DataFrame(
    [
        *[("A", "Garage", "G1"), ("B", "Garage", "G1"), ("D", "Garage", "G1")],
        *[("A", "Person", "P1"), ("B", "Person", "P1")],
        *[("A", "Broker", "B1"), ("C", "Broker", "B1")],
        *[("C", "Person", "X"), ("E", "Garage", "X")],
        *[(c, "Policyholder", p) for c, p in zip("ABCDE", "12314", strict=True)],
    ],
    columns=["ClaimID", "party_type", "party"],
)
IDS = pd.Index(CLAIMS["ClaimID"])
ANYTHING = connected(CLAIMS, LINKS, ["Garage", "Broker", "Person"])


def test_connected_claims_match_a_hand_worked_example():
    # A: B and C (B counts once, D is the same policyholder). B: A and D. C: A. D: B. E: none.
    assert list(ANYTHING.sum(axis=1)) == [2, 2, 1, 1, 0]
    assert list(connected(CLAIMS, LINKS, ["Person"]).sum(axis=1)) == [1, 1, 0, 0, 0]


def test_confirmed_share_matches_a_hand_worked_example():
    training = pd.Series({"A": False, "B": True, "C": False, "D": False})
    share = confirmed_share(ANYTHING, IDS, training)
    # E has no connected claims, so it gets the training average of 1 in 4, not zero.
    assert dict(share) == {"A": 0.5, "B": 0, "C": 0, "D": 1, "E": 0.25}


def test_a_hidden_claim_is_left_out_of_the_share():
    # Without B, A has only C left to count, and D has nothing to check.
    share = confirmed_share(ANYTHING, IDS, pd.Series({"A": True, "C": False, "D": False}))
    assert share["A"] == 0
    assert share["D"] == pytest.approx(1 / 3)


@pytest.mark.parametrize("claim", list("ABCDE"))
def test_a_claims_own_answer_cannot_change_its_own_share(claim):
    # Only E can change through the training average, so compare claims that could be checked.
    training = pd.Series({c: c in "BC" for c in "ABCDE"})
    flipped = training.copy()
    flipped[claim] = not training[claim]
    before, after = (confirmed_share(ANYTHING, IDS, t) for t in (training, flipped))
    if claim != "E":
        assert before[claim] == after[claim]
    same_person = CLAIMS.set_index("ClaimID")["IDPH"] == dict(CLAIMS.to_numpy())[claim]
    checked = same_person & (IDS != "E")
    assert before[checked.to_numpy()].equals(after[checked.to_numpy()])


@pytest.mark.parametrize(
    ("network", "no_network", "outcome"),
    [
        ([0.04] * 10, [0.0] * 10, "continue"),
        ([0.05] * 8 + [-0.01] * 2, [0.0] * 10, "continue"),
        ([0.06] * 7 + [-0.01] * 3, [0.0] * 10, "stop and rethink"),  # only 7 of 10
        ([0.02] * 10, [0.0] * 10, "stop and rethink"),  # too small
        ([0.04] * 10, [0.02] * 10, "find the fault"),
    ],
)
def test_the_approved_rule(network, no_network, outcome):
    assert decide(pd.Series(network), pd.Series(no_network)) == outcome
