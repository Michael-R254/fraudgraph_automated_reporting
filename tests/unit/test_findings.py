"""The fixed sentences that join the findings up. Each is worked out by hand here."""

import pytest

from fraudai.reports.demo import sample_packs
from fraudai.reports.findings import pointing_away, together
from fraudai.reports.render import suggested_checks
from tests.unit.test_render import facts

GARAGE = [{"kind": "Garage", "id": "Garage 1"}]


def s1(confirmed, checked, through=None):
    cases = [
        {"claim": f"B{n}", "through": through(n) if through else GARAGE} for n in range(confirmed)
    ]
    return {
        "status": "flagged",
        "reason": "This is at or above the cut-off of 3 times the usual rate.",
        "evidence": {"checked": checked, "confirmed": cases, "usual_rate": 0.05},
    }


def text(notes):
    return " ".join(note["text"] for note in notes)


def test_confirmed_claims_through_one_garage_count_once():
    assert "All 4 confirmed claims are linked through Garage 1." in text(
        together(facts(S1=s1(4, 10)))
    )
    apart = s1(4, 10, lambda n: [{"kind": "Person", "id": f"Person {n}"}])
    assert "linked through" not in text(together(facts(S1=apart)))


@pytest.mark.parametrize(
    ("confirmed", "checked", "weak"),
    [(1, 2, True), (2, 10, True), (4, 20, False), (3, 20, True), (4, 10, False)],
)
def test_weak_and_strong_links_are_told_apart(confirmed, checked, weak):
    # The cut-off is 15%. 3 of 20 is 15%, but with one fewer it is 10%. 4 of 20 leaves 15%.
    found = text(together(facts(S1=s1(confirmed, checked))))
    assert ("weaker sign" in found, "does not rest on a single" in found) == (weak, not weak)


def test_the_busy_garage_explanation_is_checked_against_the_counts():
    def counts(total):
        evidence = {"total": total, "usual_total": 26, "through_people": []}
        return text(together(facts(S1=s1(4, 10), S2={"evidence": evidence})))

    assert "do not support a busy garage" in counts(17)
    assert "is a possible explanation" in counts(60)
    unknown = facts(S1=s1(4, 10), S2={"status": "could not check", "evidence": {"total": 3}})
    assert "busy garage" not in text(together(unknown))  # nothing to compare with


def test_the_sample_claims_say_what_their_evidence_shows():
    packs = {p.pack_id.split("/")[1]: p.read() for p in sample_packs()}
    found = text(together(packs["3120_12"]))
    assert "All 11 confirmed claims are linked through Garage 144." in found
    assert "17 connected claims, and 26 is usual, so the counts do not support" in found
    assert "S1 and R1 measure the same thing." in found
    assert "Car age in years: 4.3, against 7.7" in text(pointing_away(packs["3120_12"]))
    assert together(packs["9396_11"]) == []  # nothing flagged


def test_could_not_check_is_never_listed_as_nothing_found():
    pack = facts(S1={"status": "could not check", "score": None})
    first, last = pointing_away(pack)
    assert "Links to confirmed cases" not in first["text"]
    assert last["text"].startswith("Could not check: Links to confirmed cases.")


def test_advice_for_s2_matches_the_check_that_set_it_off():
    """It asked how people know each other when the flag was for having too few connections."""
    evidence = {
        "total": 10,
        "usual_total": 26,
        "through_people": [{"claim": "B1", "people": ["Person 1"]}],
    }

    def advice(reason):
        pack = facts(S2={"status": "flagged", "reason": reason, "evidence": evidence})
        checks = suggested_checks(pack, {s["id"]: s for s in pack["signals"]})
        return " ".join(c["text"] for c in checks)

    few = advice("This is at or beyond the cut-off. This is below the cut-off.")
    assert "everyone involved is named" in few and "know each other" not in few
    many = advice("This is not beyond the cut-off. This is at or above the cut-off.")
    assert "know each other" in many and "everyone involved is named" not in many
