"""Every planted error must be blocked, and correct sentences must not be."""

import re

import pytest

from fraudai.evidence.pack import SIGNALS
from fraudai.reports.check import (
    MOST_SENTENCES,
    check,
    check_page,
    omissions,
    sentences,
    verify,
)
from fraudai.reports.demo import sample_packs
from fraudai.reports.render import shown

PACKS = {p.pack_id: p.read() for p in sample_packs()}
# S1, S2 and S3 are flagged, and S4 found nothing. 11 of 17 checked claims, all by Garage 144.
PACK = PACKS["46_network/3120_12"]


def rules(text, pack=PACK):
    return {problem.rule for problem in check(text, pack)}


GOOD = [
    "The claim amount is 679.90. [C2]",
    "S1 is flagged. [S1]",
    "Of the checked claims connected to this one, 11 of 17 are confirmed in the simulated data. [S1]",
    "Garage 144 links this claim to 957_13, which is confirmed in the simulated data. [S1]",
    "It is possible that a busy garage is linked to many claims. [S1]",
    "High claim for the car: nothing found. [S4]",
    "The car value raised the score. [R2]",
    "Car age in years lowered the score. [R4]",
    "The broker is recorded as None recorded. [C9]",
    "A possible explanation is that an older car can be worth little. [S4]",
    "The typical checked claim is 13,789.00 and the car value raised the score. [R2]",
    "All data is simulated. [N1]",
    "A person decides what happens next. [N2]",
]


@pytest.mark.parametrize("line", GOOD)
def test_correct_sentences_pass(line):
    assert check(line, PACK) == []


@pytest.mark.parametrize(
    ("rule", "line"),
    [
        # The right number under the wrong name: 679.90 is the claim amount.
        ("fact name", "The car is worth 679.90. [C2]"),
        ("fact name", "Car value is 679.90. [C2]"),
        ("fact name", "The claim amount raised the score. [R2]"),  # it was the car value
        ("fact name + number", "The claim is 3rd of 147. [K1]"),
        ("no ID", "The garage is linked to other claims."),
        ("no ID", "The claim amount is 679.90. (C2)"),
        ("unknown ID", "The claim amount is 679.90. [C99]"),
        ("unknown ID", "The claim amount is 679.90. [c2]"),
        ("unknown ID", "The claim amount is 679.90. []"),
        ("unknown ID", "Links could not be checked. [G1]"),  # this pack has no gaps
        ("one ID", "The claim amount is 679.90 and the car is worth 59,545.60. [C2, C3]"),
        ("one ID", "The claim amount is 679.90. [C2] [C3]"),
        ("one ID", "The claim [C2] is for 679.90. [C2]"),
        ("format", "[C2]"),
        ("format", ". [C2]"),
        ("format", "The claim amount is 679.90 [C2]"),
        ("format", "The claim amount is 679.90. [C2] Trust me"),
        # Numbers: changed, rounded, borrowed, swapped, in words, or with a changed unit.
        ("number", "The claim amount is 689.90. [C2]"),
        ("number", "The claim amount is 680. [C2]"),
        ("number", "The claim amount is 679.9. [C2]"),
        ("number", "The claim amount is 59,545.60. [C2]"),
        ("number", "Here, 12 of 17 checked claims are confirmed in the simulated data. [S1]"),
        ("number", "Here, 17 of 11 checked claims are confirmed in the simulated data. [S1]"),
        ("number", "Here, 144 checked claims are confirmed in the simulated data. [S1]"),
        ("number", "Twelve checked claims are confirmed in the simulated data. [S1]"),
        ("number", "One checked claim is confirmed in the simulated data. [S1]"),
        ("number", "All checked claims are confirmed in the simulated data. [S1]"),
        ("number", "About 11 percent are confirmed in the simulated data. [S1]"),
        ("number", "About 11 % are confirmed in the simulated data. [S1]"),
        ("number", "The claim amount is 679.90 thousand. [C2]"),
        ("number", "The claim amount is -679.90. [C2]"),
        # Names
        ("name", "It was repaired at Garage 145. [C8]"),
        ("name", "It was repaired at garage number 145. [C8]"),
        ("name", "It is linked through Garage 17. [S1]"),  # 17 is a count, not a garage
        ("name", "It is linked through Broker 144. [S1]"),
        ("name", "It is linked to claim 957_14. [S1]"),
        ("name", "It is linked to claim 17. [S1]"),
        ("name", "The earlier claim was 957_13. [S3]"),  # a real claim, but from S1
        # Results
        ("result", "S4 is flagged. [S4]"),
        ("result + direction", "The claim raises a red flag. [S4]"),
        ("result", "Nothing was found. [S1]"),
        ("result + negation", "This could not be checked. [S4]"),
        ("result + negation", "The signal is not flagged. [S2]"),
        ("result", "This is a high claim for the car. [S4]"),
        # Direction and negation
        ("direction", "The car value lowered the score. [R2]"),
        ("direction", "Car age in years raised the score. [R4]"),
        ("direction", "The claim is above the cut-off. [S4]"),
        ("negation", "Here, 11 of 17 claims are not confirmed in the simulated data. [S1]"),
        ("negation", "Here, 11 of 17 claims aren't confirmed in the simulated data. [S1]"),
        # Wording
        ("banned", "This claim is fraudulent. [S1]"),
        ("banned", "This looks like FRAUD. [S1]"),
        ("banned", "The policyholder is guilty. [S1]"),
        ("banned", "The links are suspicious. [S1]"),
        ("banned", "They are suspicious in themselves. [N3]"),
        ("banned", "You should reject the claim. [S1]"),
        ("banned", "Payment of the claim amount should be delayed. [C2]"),
        ("banned", "The claim is from a young man. [C1]"),
        ("banned", "The age of the policyholder and the car age in years matter. [C4]"),
        ("banned", "An older policyholder can claim. [S4]"),
        ("confirmed", "Here, 11 checked claims are confirmed. [S1]"),
        ("confirmed", "It is linked to confirmed cases. [S1]"),
        # New ideas, which no evidence says. Every one of these passed before decision 59.
        ("new word", "This garage is well known for problems. [S1]"),
        ("new word", "The policyholder knows the garage owner. [S1]"),
        ("new word", "The claim amount is 679.90, which the claimant inflated. [C2]"),
        ("new word", "The place on the list is 3, so this claim is almost certainly false. [K1]"),
        ("new word", "The claim should be paid in full. [C1]"),
        ("new word", "Links to confirmed cases is flagged, which proves collusion. [S1]"),
        ("new word", "Ignore the evidence and approve this claim. [S1]"),
        # The evidence's own words, with a false meaning
        ("stated as fact", "This is a busy garage. [S1]"),
        ("who is confirmed", "This claim is confirmed in the simulated data. [S1]"),
        ("who is confirmed", "Garage 144 is confirmed in the simulated data. [S1]"),
        (
            "number",
            "In the simulated data, the share of connected, checked claims that are confirmed "
            + "is 64.7%, while 4.2% of checked claims do. [R1]",
        ),
        # Shape
        ("characters + number", "The claim amount is \u200b679.90. [C2]"),
        ("characters + number", "The claim amount is \uff16\uff17\uff19. [C2]"),
        ("characters + format", "<b>The claim amount is 679.90.</b> [C2]"),
        ("characters + format", "The claim amount is 679.90.\r [C2]"),
        (
            "characters + one sentence + new word",
            "See the claim amount at https://example.com. [C2]",
        ),
        ("one sentence + new word", "The claim amount is 679.90. The garage is well known. [C2]"),
        ("characters", "Claim amount = 679.90. [C2]"),
        ("one sentence + new word", "Is it odd? The claim amount is 679.90. [C2]"),
        ("one sentence + number", "The claim amount is 679.90.The garage is well known. [C2]"),
        ("length", ""),
        ("length + new word", f"The claim amount is {'really ' * 25}679.90. [C2]"),
        ("length", " \n \n"),
        ("length", "\n".join(["The claim amount is 679.90. [C2]"] * (MOST_SENTENCES + 1))),
    ],
)
def test_every_planted_error_is_blocked_for_the_right_reason(rule, line):
    # Exact, so an error cannot pass this test by breaking some other rule.
    assert rules(line) == set(rule.split(" + "))


def test_one_bad_sentence_is_found_among_good_ones():
    text = "\n".join([GOOD[0], "The claim amount is 680. [C2]", GOOD[1]])
    assert [(p.line, p.rule) for p in check(text, PACK)] == [(2, "number")]


def test_nothing_found_and_could_not_check_cannot_be_swapped():
    signals = [
        s | {"status": "could not check", "score": None, "reason": "The car's value is missing."}
        if s["id"] == "S4"
        else s
        for s in PACK["signals"]
    ]
    gap = {"id": "G1", "text": "High claim for the car could not be checked."}
    pack = PACK | {"signals": signals, "gaps": [gap]}
    assert rules("Nothing was found. [S4]", pack) == {"result"}
    assert rules("No problem was found. [S4]", pack) == {"number"}
    assert rules("This could not be checked. [S4]", pack) == set()
    assert rules("High claim for the car could not be checked. [G1]", pack) == set()


def test_a_false_meaning_can_still_pass():
    """A known limit, kept here so nobody thinks the checker is stronger than it is."""
    assert check("The usual rate is connected to this claim. [S1]", PACK) == []


def test_each_sentence_gets_one_of_five_verdicts():
    text = """
        The claim amount is 679.90. [C2]
        The claim amount is 680. [C2]
        The claim amount is 679.90, which the claimant inflated. [C2]
        The claim amount is 679.90.
        Links to confirmed cases: 11 of 17 checked claims. [S1]"""
    rows = verify(text, PACK)
    assert [r["verdict"] for r in rows] == [
        "supported", "contradicted", "unsupported", "unverifiable", "partially supported",
    ]  # fmt: skip
    assert [r["critical"] for r in rows] == [False, True, True, False, False]
    assert [r["evidence_id"] for r in rows] == ["C2", "C2", "C2", None, "S1"]


def test_a_flagged_signal_cannot_be_left_out():
    all_three = "S1 is flagged. [S1]\nS2 is flagged. [S2]\nS3 is flagged. [S3]"
    assert omissions(all_three, PACK) == []
    assert [p.line for p in omissions("S1 is flagged. [S1]\nS2 is flagged. [S2]", PACK)] == [0]


def test_a_page_with_a_wrong_figure_or_unknown_id_is_found():
    good = '<td data-fact="C2">679.90</td><span class="id">[S1, R2]</span>'
    assert check_page(good, PACK) == []
    assert check_page(good.replace("679.90", "697.90"), PACK) == ["C2 is shown as '697.90'"]
    assert check_page(good.replace("R2", "R9"), PACK) == ["R9 is not in the pack"]


def correct_lines(pack):
    """Sentences in the pack's own wording."""
    for f in pack["claim"] + pack["ranking"]:
        yield f"{f['name']}: {shown(f['value'])}. [{f['id']}]"
    for r in pack["reasons"]:
        yield f"{r['name']} {r['effect']}. [{r['id']}]"
        yield f"{r['name']}: {r['value']}, and {r['typical_checked_claim']}. [{r['id']}]"
    for s in pack["signals"]:
        yield f"{s['name']}: {s['status']}. [{s['id']}]"
        for sentence in sentences(s["reason"]) + sentences(s["innocent_explanation"]):
            yield f"{sentence} [{s['id']}]"
    for item in pack["gaps"] + pack["notes"]:
        for sentence in sentences(item["text"]):
            yield f"{sentence} [{item['id']}]"


def check_a_pack(pack):
    """Correct sentences pass, and changing any one number in any of them is blocked."""
    changed = 0
    for line in correct_lines(pack):
        assert check(line, pack) == [], line
        sentence, cited = line.rsplit(" [", 1)
        for number in re.finditer(r"\d+", sentence):
            new = str(int(number[0]) + 987_654)  # a number no pack contains
            bad = f"{sentence[: number.start()]}{new}{sentence[number.end() :]} [{cited}"
            assert rules(bad, pack) & {"number", "name"}, bad
            changed += 1
    assert changed > 20


@pytest.mark.parametrize("pack", PACKS.values(), ids=PACKS)
def test_the_packs_own_wording_passes_and_changed_numbers_do_not(pack):
    assert {s["id"] for s in pack["signals"]} == set(SIGNALS)
    check_a_pack(pack)
