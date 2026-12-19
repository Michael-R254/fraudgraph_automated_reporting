import dataclasses
import json

import numpy as np
import pandas as pd
import pytest

from fraudai.evidence.pack import build, lock, reasons
from fraudai.ranking.model import Review
from fraudai.signals import COULD_NOT_CHECK, FLAGGED, NOTHING_FOUND, Finding

FACTS = {"amount": 100.5, "broker": None}


def test_the_same_facts_make_nothing_new():
    first = lock("x/A", FACTS)
    assert first.version == 1
    assert lock("x/A", dict(reversed(FACTS.items())), first) is first  # order does not matter
    assert lock("x/A", FACTS | {"amount": np.float64(100.5 + 1e-12)}, first) is first


def test_a_changed_fact_makes_version_2_and_leaves_version_1_alone():
    first = lock("x/A", FACTS)
    before = dataclasses.astuple(first)
    second = lock("x/A", FACTS | {"amount": 100.51}, first)
    assert (second.version, second.read()["amount"]) == (2, 100.51)
    assert second.fingerprint != first.fingerprint
    assert dataclasses.astuple(first) == before
    assert lock("x/A", FACTS, second).version == 3  # going back is a change too


@pytest.mark.parametrize(
    "change", [{"content": '{"amount": 1}'}, {"version": 2}, {"pack_id": "x/B"}]
)
def test_a_pack_changed_after_locking_is_refused(change):
    changed = dataclasses.replace(lock("x/A", FACTS), **change)
    with pytest.raises(ValueError, match="changed after locking"):
        changed.read()
    with pytest.raises(ValueError):
        lock("x/A", FACTS, changed)


def test_a_pack_cannot_follow_another_claims_pack():
    with pytest.raises(ValueError, match="not an earlier version"):
        lock("x/B", FACTS, lock("x/A", FACTS))


@pytest.fixture
def result():
    """Claim A is new. B, C and D are checked."""
    ids = list("ABCD")
    claims = pd.DataFrame(
        {
            "ClaimID": ids,
            "ClaimAmountOrig": 99.0,
            "ValueCar": 999.0,
            "AgeCar": 5.0,
            "Coverage": ["TPL", "TPL", "PO", "PO"],
            "NrContractsPH": [1, 2, 2, 1],
            "nPersons": 0,
            "Garage": "Garage 1",
            "Broker": None,
        }
    )
    inputs = pd.DataFrame(
        {
            "NrContractsPH": [1.0, 2, 2, 1],
            "log_amount": np.log1p([99.0, 9, 9, 9]),
            "has_broker": [0.0, 1, 1, 0],
            "AgeCar": 5.0,
            "from_training": [0.25, 0.1, 0.1, 0.1],
        },
        index=ids,
    )
    pushes = {
        "NrContractsPH": 0.9,
        "log_amount": 0.2,
        "has_broker": 0.5,
        "Coverage": 0.1,
        "AgeCar": -0.1,
        "from_training": -0.7,
    }
    found = {s: {"A": Finding(NOTHING_FOUND, 0.0, "Fine.", {})} for s in ("S2", "S3", "S4")}
    found["S1"] = {"A": Finding(COULD_NOT_CHECK, None, "None checked yet.", {"checked": 0})}
    ranked = pd.DataFrame({"rank": [1], "ClaimID": ["A"], "score": [0.5], "for_review": [True]})
    return Review(
        "x",
        "f",
        claims,
        pd.Index(list("BCD")),
        ranked,
        found,
        inputs,
        pd.DataFrame([pushes], ["A"]),
    )


def test_reasons_are_the_top_three_up_and_one_down(result):
    shown = [
        (r["name"], r["value"], r["typical_checked_claim"], r["effect"])
        for r in reasons(result, "A")
    ]
    assert shown == [
        ("Contracts the policyholder has", "1", "1.7", "raised the score"),
        ("Has a broker", "no", "67% of checked claims do", "raised the score"),
        ("Claim amount", "99.00", "9.00", "raised the score"),
        (
            "Share of connected, checked claims that are confirmed",
            "25.0%",
            "10.0%",
            "lowered the score",
        ),
    ]


def test_an_input_that_changed_nothing_is_never_a_reason(result):
    result.pushes.loc["A"] = [0.9, 0, 0, 0, 0, 0]
    assert [r["name"] for r in reasons(result, "A")] == ["Contracts the policyholder has"]


def test_words_are_compared_with_how_many_claims_share_them(result):
    result.pushes.loc["A"] = [0, 0, 0, 0.5, 0, 0]
    (reason,) = reasons(result, "A")
    assert (reason["value"], reason["typical_checked_claim"]) == (
        "TPL",
        "33% of checked claims are the same",
    )


def test_every_fact_has_its_own_id_and_gaps_are_not_shown_as_nothing_found(result):
    pack = lock("x/A", build(result, "A")).read()
    parts = ("claim", "ranking", "reasons", "signals", "gaps", "notes")
    ids = [item["id"] for part in parts for item in pack[part]]
    assert len(ids) == len(set(ids))
    assert [s["status"] for s in pack["signals"]].count("could not check") == 1
    assert pack["gaps"] == [
        {"id": "G1", "text": "Links to confirmed cases could not be checked. None checked yet."}
    ]
    broker = next(fact for fact in pack["claim"] if fact["name"] == "Broker")
    assert broker["value"] is None  # missing stays missing


def test_a_signal_result_that_changes_makes_a_new_version(result):
    first = lock("x/A", build(result, "A"))
    result.signals["S3"]["A"] = Finding(FLAGGED, 1.0, "Repeat.", {"earlier": []})
    assert lock("x/A", build(result, "A"), first).version == 2


def test_the_wording_never_accuses(result):
    text = json.dumps(build(result, "A"), default=str).lower()
    assert "fraud" not in text
    assert "guilty" not in text


def test_a_claim_not_sent_for_review_gets_no_pack(result):
    result.ranked["for_review"] = False
    with pytest.raises(ValueError, match="not on the review list"):
        build(result, "A")
