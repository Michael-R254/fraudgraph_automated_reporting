import pytest

from fraudai.evidence.pack import lock
from fraudai.reports import reader_test
from fraudai.reports.llm import Summary
from fraudai.reports.reader_test import (
    ANSWERS,
    CASE_A,
    END,
    GIVEN,
    READERS,
    accepted,
    choose,
    score,
    version,
)
from tests.unit.test_render import facts


def packs():
    """Three packs for each dataset and flag, plus case A."""
    made = [lock(CASE_A, facts(S4={"status": "flagged"}))]
    for dataset in ("46_network", "46_no_network"):
        for n in range(3):
            made.append(lock(f"{dataset}/F{n}", facts(S4={"status": "flagged"})))
            made.append(lock(f"{dataset}/Q{n}", facts()))
    return made


def test_the_cases_follow_the_agreed_rule_and_repeat_with_the_same_seed():
    chosen = choose(packs(), 42)
    assert chosen == choose(list(reversed(packs())), 42)
    ids = {case: locked.pack_id for case, locked in chosen.items()}
    assert ids["A"] == CASE_A
    assert ids["B"].startswith("46_network/Q")
    assert ids["C"].startswith("46_no_network/F")
    assert ids["D"].startswith("46_no_network/Q")


def test_every_case_is_seen_both_ways_and_every_reader_sees_two_of_each():
    for case in "ABCD":
        assert sum(version(r, case) == "tailored" for r in READERS) == 4
    for reader in READERS:
        assert sum(version(reader, c) == "tailored" for c in "ABCD") == 2
    assert [version("R1", c) for c in "ABCD"] == ["tailored"] * 2 + ["generic"] * 2


def test_correct_reasons_are_flagged_signals_and_the_top_three_that_raised_the_score():
    pack = facts(S3={"status": "flagged"})
    pack["reasons"] = [
        {"id": f"R{n}", "name": f"Detail {n}", "push": push}
        for n, push in enumerate([0.1, -2, 0.9, 0.5, 0.7], start=1)
    ]
    assert accepted(pack) == "S3 Repeat claims; R3 Detail 3; R5 Detail 5; R4 Detail 4"


@pytest.fixture
def made(tmp_path, monkeypatch):
    monkeypatch.setattr(reader_test, "FOLDER", tmp_path)
    chosen = choose(packs(), 42)
    result = reader_test.make(
        chosen, dict.fromkeys(p.pack_id for p in packs()), lambda _: Summary("x")
    )
    assert len(list(tmp_path.glob("case_*.html"))) == 8
    return result


def sheets(made, finished=("R1", "R2"), partly=("R3",)):
    answers = [row | dict.fromkeys(ANSWERS + ["note"], "") for row in made["answers"]]
    end = [row | dict.fromkeys(END + ["note"], "") for row in made["end"]]
    for row in answers:
        if row["reader"] in finished or (row["reader"] in partly and row["case"] == "A"):
            row |= {"decision": "No action", "confidence": "4", "why_on_list": "Car value",
                    "why_correct": "yes" if row["version"] == "tailored" else "no",
                    "check_first": "The repair estimate"}  # fmt: skip
    for row in end:
        if row["reader"] in finished:
            row |= dict.fromkeys(END, "yes") | {"helped_more": "Tailored", "why": "Clearer"}
    return answers, end


def test_scoring_keeps_finished_readers_and_counts_those_who_did_not_finish(made):
    result = score(*sheets(made), made)
    assert result["status"] == {"finished": 2, "did not finish": 1, "not asked": 5}
    tailored = result["by_version"]["tailored"]
    assert tailored["answers"] == tailored["why_correct"] == tailored["median_confidence"] == 4
    assert result["by_version"]["generic"]["why_correct"] == 0
    assert result["helped_more"] == {"tailored": 2}


def test_scoring_refuses_a_changed_page_or_an_answer_that_is_not_allowed(made):
    answers, end = sheets(made)
    answers[0]["version"] = "generic" if answers[0]["version"] == "tailored" else "tailored"
    with pytest.raises(ValueError, match="does not match"):
        score(answers, end, made)
    answers, end = sheets(made)
    answers[0]["confidence"] = "7"
    with pytest.raises(ValueError, match="R1 case A"):
        score(answers, end, made)
    assert set(GIVEN) <= set(answers[0])
