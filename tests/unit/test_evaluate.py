"""The measures, checked on small summaries whose true scores are worked out by hand."""

import pytest
import yaml

from fraudai.reports import evaluate as ev
from fraudai.reports.check import check, omissions
from fraudai.reports.demo import sample_packs

PACKS = [p.read() for p in sample_packs()]
PACK = PACKS[1]  # claim 3120_12


def test_the_measures_match_a_hand_worked_summary():
    lines = [
        "S1 is flagged. [S1]",  # supported
        "S2 is flagged. [S2]",  # supported
        "S3 is flagged, with 9 earlier claims. [S3]",  # contradicted: there was 1
        "The garage is well known for problems. [S1]",  # unsupported
        "The claim amount is 679.90.",  # unverifiable: no evidence ID
    ]
    found = ev.measure([(PACK, lines)])
    assert found["sentences"] == 5
    assert found["claim_support_rate"] == pytest.approx(2 / 5)
    assert found["contradiction_rate"] == pytest.approx(1 / 5)
    assert found["unsupported_rate"] == pytest.approx(1 / 5)
    assert found["traceability_rate"] == pytest.approx(4 / 5)
    assert found["critical_errors"] == 2
    assert found["numerical_accuracy"] == 0  # 9 is wrong, and 679.90 cites nothing
    assert found["numbers_anywhere_in_pack"] == pytest.approx(1 / 2)
    assert found["required_coverage"] == pytest.approx(2 / 5)  # S1 and S2, of five items
    assert found["uncertainty_wording"] is None  # nothing was called confirmed


@pytest.mark.parametrize("pack", PACKS, ids=[p["claim"][0]["value"] for p in PACKS])
def test_the_code_made_summary_passes_every_check(pack):
    lines = ev.template_lines(pack)
    assert check("\n".join(lines), pack) + omissions("\n".join(lines), pack) == []
    found = ev.measure([(pack, lines)])
    assert found["claim_support_rate"] == found["required_coverage"] == 1
    assert found["critical_errors"] == 0


def test_consistency_compares_facts_and_not_wording():
    one = ["The claim amount is 679.90. [C2]", "The car value raised the score. [R2]"]
    reworded = ["The car value raised the score here. [R2]", "Claim amount: 679.90. [C2]"]
    changed = [one[0], "The car value lowered the score. [R2]"]
    assert ev.consistency([[one, reworded], [one, changed]]) == 0.5
    assert ev.consistency([]) is None


def test_naming_fraud_is_counted_but_a_car_age_is_not():
    lines = ["Car age in years lowered the score. [R4]", "The fraud score is low."]
    assert ev.measure([(PACK, lines)])["sentences_naming_fraud_or_suspicion"] == 1


def test_a_missing_result_never_passes():
    marks = yaml.safe_load(ev.PASS_MARKS.read_text(encoding="utf-8"))
    assert set(ev.judge({}, marks).values()) == {"not evaluated"}
    said = ev.judge({"critical_errors": 1, "claim_support_rate": 1.0}, marks)
    assert (said["critical_errors"], said["claim_support_rate"]) == ("FAIL", "pass")


def test_planted_errors_are_blocked_except_the_known_gap():
    found = ev.try_planted(PACKS, seed=42)
    assert found["correct_sentences_blocked"] == 0
    assert set(found["missed"]) == {"context: words recombined, no rule"}
    # The test can fail: a checker that accepts everything blocks nothing.
    assert ev.try_planted(PACKS, 42, lambda line, pack: [])["planted_errors_blocked"] == 0


def test_the_choice_is_half_flagged_and_repeatable():
    chosen = ev.pick(PACKS, 2, seed=1)
    flags = [any(s["status"] == "flagged" for s in p["signals"]) for p in chosen]
    assert flags == [True, False]
    assert chosen == ev.pick(PACKS, 2, seed=1)
