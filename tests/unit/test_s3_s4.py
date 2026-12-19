import pandas as pd
import pytest

from fraudai.ingest.load import MOTOR, load
from fraudai.ranking.baseline import claim_details
from fraudai.settings import load_settings
from fraudai.signals.s3_repeat import s3_repeat
from fraudai.signals.s4_amount import judge, s4_amount


def repeats(*rows):
    claims = pd.DataFrame(rows, columns=["ClaimID", "ContractID", "ClaimDate"])
    return s3_repeat(claims, years=1)


def test_s3_flags_the_later_claim_only_and_lists_the_earlier_ones():
    found = repeats(("A", "P", 1.0), ("C", "P", 2.0), ("B", "P", 1.5), ("D", "Other", 1.9))
    assert (found["A"].status, found["A"].score) == ("nothing found", 0)  # looks back only
    assert (found["C"].status, found["C"].score) == ("flagged", 1)
    assert found["C"].evidence == {
        "earlier": [{"claim": "B", "years_before": 0.5}, {"claim": "A", "years_before": 1.0}]
    }
    assert found["C"].reason == (
        "There were 2 earlier claims on the same policy in the year before this one."
    )
    assert found["D"].status == "nothing found"  # a different policy


def test_s3_ignores_an_earlier_claim_more_than_a_year_before():
    assert repeats(("A", "P", 1.0), ("B", "P", 2.25))["B"].status == "nothing found"


def test_s3_missing_details_are_could_not_check():
    found = repeats(("A", "P", None), ("B", None, 1.0), ("C", "P", 2.0))
    for claim in "AB":
        assert (found[claim].status, found[claim].score) == ("could not check", None)
    assert found["C"].status == "could not check"  # A may have been within the year
    # A known earlier claim is enough, even if another has no date.
    assert repeats(("A", "P", None), ("B", "P", 1.5), ("C", "P", 2.0))["C"].status == "flagged"


@pytest.mark.parametrize(
    ("amount", "value", "status", "score"),
    [
        (1000, 2000, "flagged", 0.5),  # exactly half
        (999, 2000, "nothing found", 0.4995),
        (5000, 50000, "nothing found", 0.1),  # large, but so is the car's value
        (1000, 0, "could not check", None),
        (float("nan"), 2000, "could not check", None),
        (1000, float("nan"), "could not check", None),
    ],
)
def test_s4_three_results(amount, value, status, score):
    finding = judge(amount, value, 0.5)
    assert (finding.status, finding.score) == (status, score)


def test_the_reasons_give_the_figures_and_never_accuse():
    finding = judge(1200, 2000, 0.5)
    assert finding.reason == (
        "The claim is for 1,200.00 and the car is worth 2,000.00, so the claim is 60.0% of the "
        "car's value. This is at or above the cut-off of 50%."
    )
    found = repeats(("A", "P", 1.0), ("B", "P", 1.5), ("C", "Q", None))
    for text in (finding.reason, *(f.reason for f in found.values())):
        assert "fraud" not in text.lower()
        assert "guilty" not in text.lower()


@pytest.mark.skipif(not MOTOR.exists(), reason="run simulator/make_data.py first")
def test_both_match_the_stage_2_baseline_for_every_claim():
    settings = load_settings()
    claims = load(f"{settings.development_seed}_network").claims
    details = claim_details(claims)
    for found, column in (
        (s3_repeat(claims, settings.s3_years), "earlier_claim_within_a_year"),
        (s4_amount(claims, settings.s4_share_of_value), "amount_over_car_value"),
    ):
        scores = pd.Series({claim: f.score for claim, f in found.items()})
        pd.testing.assert_series_equal(
            scores, details[column], check_names=False, check_index_type=False
        )
