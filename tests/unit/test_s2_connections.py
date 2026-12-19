import pytest

from fraudai.signals.s2_connections import judge, s2_connections


def claim(name="C", total=24, people=1, named=1, brokers=0, garages=1):
    shared = [{"claim": f"P{n}", "people": ["Person 1"]} for n in range(people)]
    return {
        "claim": name,
        "garages": garages,
        "brokers": brokers,
        "people_named": named,
        "total": total,
        "through_garage": total - people,
        "through_broker": 0,
        "through_people": shared,
    }


@pytest.mark.parametrize(
    ("changes", "status", "score"),
    [
        ({"people": 3}, "flagged", 1),  # exactly 3 times the average of 1
        ({"people": 2}, "nothing found", 1),
        ({"total": 16}, "flagged", 16 / 24),  # exactly 1.5 times fewer
        ({"total": 17}, "nothing found", 17 / 24),
        ({"total": 72}, "nothing found", 3),  # a busy garage alone is never flagged
        ({"garages": 0, "total": 1}, "could not check", None),
    ],
)
def test_the_three_results(changes, status, score):
    finding = judge(claim(**changes), [24] * 30, [1] * 30, 3, 1.5, 30)
    assert (finding.status, finding.score) == (status, score)


def test_an_average_that_rounds_badly_is_still_at_the_cut_off():
    # 3 of 10 similar claims share 1 person, so the average is 0.3 and 10 x 0.3 is 3.
    assert judge(claim(people=3), [24] * 10, [1] * 3 + [0] * 7, 10, 1.5, 10).status == "flagged"


def test_no_people_named_is_not_flagged_and_the_reason_says_so():
    finding = judge(claim(people=0, named=0), [24] * 30, [0] * 30, 3, 1.5, 30)
    assert finding.status == "nothing found"
    assert "names no other people" in finding.reason


@pytest.mark.parametrize(
    ("totals", "people"),
    [([24] * 29, [1] * 30), ([24] * 30, [1] * 29), ([0] * 30, [1] * 30)],
)
def test_too_little_to_compare_with_is_could_not_check(totals, people):
    finding = judge(claim(people=9), totals, people, 3, 1.5, 30)
    assert (finding.status, finding.score) == ("could not check", None)


def test_the_reason_gives_the_figures_and_never_accuses():
    finding = judge(claim(total=10, people=4), [24] * 30, [1] * 30, 3, 1.5, 30)
    assert finding.reason == (
        "Connected to 10 other claims. The usual number for claims without a broker is 24. "
        "This is at or beyond the cut-off of 1.5 times fewer. It shares people with 4 other "
        "claims. The average for claims naming as many people is 1.0. This is at or above the "
        "cut-off of 3 times the average."
    )
    assert "fraud" not in finding.reason.lower()
    assert "guilty" not in finding.reason.lower()


def test_claims_with_and_without_a_broker_are_compared_separately():
    claims = [claim(f"none{n}", total=26) for n in range(3)]
    claims += [claim(f"has{n}", total=62, brokers=1) for n in range(3)]
    claims += [claim("odd", total=26, brokers=1), claim("no garage", total=0, garages=0)]
    found = s2_connections(claims, 3, 1.5, 3)
    assert found["none0"].status == found["has0"].status == "nothing found"
    assert found["odd"].status == "flagged"  # 26 is usual only without a broker
    assert found["odd"].evidence["usual_total"] == 62
    assert found["none0"].evidence["usual_total"] == 26
    assert found["no garage"].status == "could not check"
