"""Needs Neo4j running. Every test undoes its own changes."""

import numpy as np
import pandas as pd
import pytest

from fraudai.db import connect_neo4j
from fraudai.graph.load import apply_constraints, development_data, refuse_other_loads, write
from fraudai.ingest.load import MOTOR, Loaded
from fraudai.ranking.quick_links import confirmed_share, connected
from fraudai.signals.s1_confirmed import s1_confirmed
from fraudai.signals.s2_connections import read_counts, s2_connections


@pytest.fixture
def undone():
    """A transaction that is always rolled back."""
    with connect_neo4j() as driver:
        apply_constraints(driver)
        with driver.session() as session, session.begin_transaction() as transaction:
            yield transaction
            transaction.rollback()


def add(transaction, claims):
    """claims: claim ID -> (policyholder, garage, other people)."""
    links = []
    for claim, (policyholder, garage, people) in claims.items():
        links += [(claim, "Policyholder", policyholder), (claim, "Garage", garage)]
        links += [(claim, "Person", person) for person in people]
    frame = pd.DataFrame({"ClaimID": list(claims)}).assign(
        ContractID="T", ClaimAmountOrig=1.0, ClaimDate=1.0, ValueCar=1.0, Police="No"
    )
    links = pd.DataFrame(links, columns=["ClaimID", "party_type", "party"])
    data = Loaded(frame.assign(source_file="t"), links.assign(source_file="t"), None, {})
    write(transaction, data, "only-used-by-tests")


def test_s1_matches_hand_worked_examples(undone):
    busy = {f"T-busy{n}": (f"T-h{n}", "T-Busy garage", []) for n in range(20)}
    add(
        undone,
        {
            "T-suspicious": ("T-x", "T-Garage", ["T-Person"]),
            "T-sibling": ("T-x", "T-Garage", []),  # same policyholder, so never counted
            "T-a": ("T-ha", "T-Garage", ["T-Person"]),
            "T-b": ("T-hb", "T-Garage", []),
            "T-lookalike": ("T-y", "T-Busy garage", []),
            "T-alone": ("T-z", "T-Quiet garage", []),
            **busy,
        },
    )
    checked = {"T-sibling", "T-a", "T-b", *busy}
    confirmed = {"T-sibling", "T-a", "T-b", "T-busy0"}
    hidden = {"T-suspicious", "T-lookalike", "T-alone"}
    found = s1_confirmed(undone, checked, confirmed, hidden, times_usual=3)

    assert (found["T-suspicious"].status, found["T-suspicious"].score) == ("flagged", 1.0)
    # T-a shares a garage and a person, but counts once.
    garage = {"kind": "Garage", "id": "T-Garage"}
    assert found["T-suspicious"].evidence == {
        "checked": 2,
        "confirmed": [
            {"claim": "T-a", "through": [garage, {"kind": "Person", "id": "T-Person"}]},
            {"claim": "T-b", "through": [garage]},
        ],
        "usual_rate": 4 / 23,
    }
    # One confirmed case at a busy garage is not unusual.
    assert (found["T-lookalike"].status, found["T-lookalike"].score) == ("nothing found", 1 / 20)
    assert (found["T-alone"].status, found["T-alone"].score) == ("could not check", None)
    # A confirmed claim does not count itself: only its 19 neighbours, none confirmed.
    assert (found["T-busy0"].score, found["T-busy0"].evidence["checked"]) == (0, 19)


@pytest.mark.skipif(not MOTOR.exists(), reason="run simulator/make_data.py first")
def test_s1_matches_the_stage_2_tables(undone):
    data, load_id = development_data()
    refuse_other_loads(undone, load_id)
    write(undone, data, load_id)
    ids = pd.Index(data.claims["ClaimID"])
    random = np.random.default_rng(1)  # made-up answers, so no real ones are needed
    training = pd.Series(random.random(len(ids)) < 0.05, index=ids)[random.random(len(ids)) < 0.8]
    table = connected(data.claims, data.links, ["Garage", "Broker", "Person"])

    checked = set(training.index)
    confirmed = set(training.index[training])
    found = s1_confirmed(undone, checked, confirmed, set(ids) - checked, times_usual=3)
    assert len(found) == len(ids)
    scores = pd.Series({claim: f.score for claim, f in found.items()}, dtype=float)[ids]
    expected = confirmed_share(table, ids, training)
    assert np.allclose(scores.fillna(training.mean()), expected, rtol=0, atol=1e-12)


def test_s2_matches_hand_worked_examples(undone):
    # Four ordinary garages, each with 4 claims naming a person nobody else names.
    usual = {
        f"T-g{g}c{n}": (f"T-h{g}{n}", f"T-Garage {g}", [f"T-Person {g}{n}"])
        for g in range(4)
        for n in range(4)
    }
    add(
        undone,
        {
            **usual,
            # Both name the same two people, who are on five claims in all.
            "T-ring1": ("T-r1", "T-Garage 0", ["T-Ann", "T-Bob"]),
            "T-ring2": ("T-r2", "T-Garage 1", ["T-Ann", "T-Bob"]),
            "T-ann": ("T-r3", "T-Garage 2", ["T-Ann"]),
            "T-own": ("T-r1", "T-Garage 3", ["T-Ann"]),  # same policyholder as T-ring1
            # A busy garage: many connections, but none through people.
            **{f"T-busy{n}": (f"T-b{n}", "T-Busy", [f"T-Person b{n}"]) for n in range(12)},
            "T-quiet": ("T-q", "T-Quiet", ["T-Person q"]),
        },
    )
    claims = [c for c in read_counts(undone) if c["claim"].startswith("T-")]
    counts = {c["claim"]: c for c in claims}
    # 4 at its garage, plus ring2 and ann through people. Two shared people still count once.
    assert (counts["T-ring1"]["total"], counts["T-ring1"]["through_garage"]) == (6, 4)
    assert counts["T-ring1"]["through_people"] == [
        {"claim": "T-ann", "people": ["T-Ann"]},
        {"claim": "T-ring2", "people": ["T-Ann", "T-Bob"]},
    ]

    found = s2_connections(claims, times_more=3, times_fewer=1.5, fewest_similar=2)
    assert found["T-ann"].status == "flagged"  # shares Ann with 3 claims, when most share none
    assert found["T-busy0"].status == "nothing found"  # the innocent lookalike
    assert found["T-busy0"].score > 1.5  # yet it has far more connections than usual
    assert (found["T-quiet"].status, found["T-quiet"].score) == ("flagged", 0)
    few = s2_connections(claims, times_more=3, times_fewer=1.5, fewest_similar=3)
    assert few["T-ring1"].status == "could not check"  # only two claims name two people


@pytest.mark.skipif(not MOTOR.exists(), reason="run simulator/make_data.py first")
def test_s2_matches_the_stage_2_tables(undone):
    data, load_id = development_data()
    refuse_other_loads(undone, load_id)
    write(undone, data, load_id)
    counts = pd.DataFrame(read_counts(undone)).set_index("claim").loc[data.claims["ClaimID"]]
    for column, kinds in (
        ("total", ["Garage", "Broker", "Person"]),
        ("through_garage", ["Garage"]),
        ("through_broker", ["Broker"]),
        ("through_people", ["Person"]),
    ):
        found = counts[column].map(len) if column == "through_people" else counts[column]
        table = connected(data.claims, data.links, kinds)
        assert (found.to_numpy() == table.sum(axis=1)).all(), column
    assert (counts["people_named"].to_numpy() == data.claims["nPersons"]).all()
    assert ((counts["brokers"] > 0).to_numpy() == data.claims["Broker"].notna()).all()
