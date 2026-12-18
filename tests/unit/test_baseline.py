import numpy as np
import pandas as pd
import pytest

from fraudai.ranking.baseline import claim_details, measure, predict


def test_measures_match_a_hand_worked_example():
    # Ranked: A yes, B no, C yes, then 17 others. PR-AUC = (1/1 + 2/3) / 2.
    # ROC-AUC = 35 of 36 yes/no pairs in the right order. Top 10% is A and B: 1 of 2 found.
    names = [chr(65 + n) for n in range(20)]
    labels = pd.Series([n in "AC" for n in names], index=names)
    score = pd.Series(range(20, 0, -1), index=names)
    assert measure(labels, score) == pytest.approx(
        {"PR-AUC": 5 / 6, "ROC-AUC": 35 / 36, "found in top 10%": 0.5}
    )


@pytest.fixture
def claims():
    """C1 to C3 are on one policy, out of order. C4 is on another policy at the same time."""
    table = pd.DataFrame(
        {
            "ClaimID": ["C3", "C1", "C2", "C4"],
            "ContractID": ["1_1", "1_1", "1_1", "2_1"],
            "ClaimDate": [5.0, 1.0, 1.5, 1.6],
            "Broker": ["Broker 1", None, None, None],
            "Police": ["Yes", "No", "No", "No"],
            "Coverage": ["TPL", "PO", "FO", "FO"],
            "Fuel": ["Diesel", "Other", "Other", "Other"],
            "ClaimAmountOrig": [100.0, 50.0, 50.0, 50.0],
            "ValueCar": [400.0, 100.0, 100.0, 100.0],
        }
    )
    return table.assign(ClaimAgeOrig=1, NrContractsPH=1, BonusMalus=0, AgeCar=2.0, nPersons=1)


def test_claim_details_match_a_hand_worked_example(claims):
    details = claim_details(claims)
    assert details.loc["C3", "amount_over_car_value"] == 0.25
    assert details.loc["C1", "log_amount"] == pytest.approx(np.log(51))
    assert dict(details["has_broker"]) == {"C3": 1, "C1": 0, "C2": 0, "C4": 0}
    # Only C2 follows another claim on its own policy within a year. C1 is not told about C2.
    assert dict(details["earlier_claim_within_a_year"]) == {"C3": 0, "C1": 0, "C2": 1, "C4": 0}


def test_only_the_agreed_details_are_used(claims):
    # 14 inputs. Coverage has three values, so it needs two yes/no columns.
    details = claim_details(claims.assign(NClaims=9, IDPH="7", Garage="Garage 1", ExpPH=3.0))
    assert len(details.columns) == 15
    assert not {"NClaims", "IDPH", "Garage", "ExpPH"} & set(details)


def test_a_test_claims_answer_cannot_change_its_own_score():
    ids = pd.Index(list("ABCDEF"))
    features = pd.DataFrame({"x": [1.0, 2, 3, 4, 5, 6]}, index=ids)
    answers = pd.Series([False, True, False, True, False, True], index=ids)
    train, test = ids[:4], ids[4:]
    pairs = [[(train, test), (test, train)]]
    changed = answers.copy()
    changed[test] = ~answers[test]
    before, after = (predict(features, a, pairs)[0] for a in (answers, changed))
    assert before[test].equals(after[test])
    assert not before[train].equals(after[train])
