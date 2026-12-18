import numpy as np
import pandas as pd
import pytest

from fraudai.ingest.load import PHYSICIANS
from fraudai.ranking.quick_sharing import (
    decide,
    make_features,
    predict,
    swap_round,
    unusual_sharing,
)


def claims(*rows):
    """Each row: provider, patient, physician, amount."""
    table = pd.DataFrame(rows, columns=["Provider", "BeneID", PHYSICIANS[0], "amount"])
    table = table.rename(columns={"amount": "InscClaimAmtReimbursed"})
    return table.assign(**dict.fromkeys(PHYSICIANS[1:]))


def test_features_match_a_hand_worked_example():
    table = claims(
        ("A", "P1", "DR1", 100),
        ("A", "P1", "DR1", 50),  # a repeat visit must not count as more sharing
        ("A", "P2", "DR2", 10),
        ("A", "P3", None, 10),
        ("B", "P1", "DR1", 5),
        ("B", "P2", "DR3", 5),
        ("C", "P1", None, 5),
    )
    features = make_features(table)
    assert features.loc["A"].to_dict() == pytest.approx(
        {
            "paid": 170,
            "claims": 4,
            "patients": 3,
            "most_shared_patients": 2,  # P1 and P2, with B
            "patients_elsewhere": 2 / 3,  # P1 and P2, not P3
            "physician_links": 1,  # DR1 also works with B
            "physicians_elsewhere": 1 / 2,  # DR1, not DR2
        }
    )
    # C has no physician recorded, so it must not be linked through a blank.
    assert features.loc["C", ["physician_links", "physicians_elsewhere"]].tolist() == [0, 0]


def random_claims(rng, providers, patients, visits):
    rows = [
        (f"R{p}", f"P{n}", None, 1)
        for n in range(patients)
        for p in rng.choice(providers, visits, replace=False)
    ]
    people = pd.DataFrame({"BeneID": [f"P{n}" for n in range(patients)]})
    return rows, people.assign(State="1", County="1")


def test_swapping_mixes_links_but_keeps_every_count():
    rng = np.random.default_rng(0)
    links = np.unique(rng.integers(0, [300, 12], size=(1500, 2)), axis=0)
    patient, provider = links.T
    county = patient % 3
    swapped = provider
    for _ in range(10):
        swapped = swap_round(swapped, patient, county, rng)
    assert (swapped != provider).mean() > 0.5
    assert len(set(zip(patient, swapped, strict=True))) == len(links)  # no link twice
    for c in range(3):  # each provider keeps its patients per county
        here = county == c
        assert np.bincount(swapped[here]).tolist() == np.bincount(provider[here]).tolist()


def test_planted_sharing_is_found_and_random_sharing_is_not():
    rng = np.random.default_rng(0)
    rows, people = random_claims(rng, providers=60, patients=1500, visits=2)
    assert unusual_sharing(claims(*rows), people, seed=1).mean() <= 0.05
    planted = [(p, f"P{n}", None, 1) for n in range(60) for p in ("X", "Y")]
    unusual = unusual_sharing(claims(*rows, *planted), people, seed=1)
    assert unusual[["X", "Y"]].all()


def test_neighbours_in_one_county_are_not_unusual():
    # Two counties with two providers each. Everyone visits both of their local providers,
    # so shuffling inside the county cannot change anything.
    rows = [(p, f"{c}{n}", None, 1) for c in "12" for n in range(30) for p in (f"{c}A", f"{c}B")]
    people = pd.DataFrame({"BeneID": [f"{c}{n}" for c in "12" for n in range(30)]})
    people = people.assign(State="1", County=people["BeneID"].str[0])
    assert not unusual_sharing(claims(*rows), people, seed=1).any()


def test_every_provider_is_scored_by_a_model_that_never_saw_it():
    index = pd.Index(list("ABCDEFGH"))
    labels = pd.Series([True, False] * 4, index=index)
    features = pd.DataFrame({"x": range(8)}, index=index)
    halves = (index[:4], index[4:])
    pairs = [halves, halves[::-1]] * 3
    scores = predict(features, labels, pairs)
    assert len(scores) == 3
    assert all(s.index.equals(index) and s.notna().all() for s in scores)
    # Changing D's answer must not change D's own score, but does change E's.
    changed = predict(features, labels.where(index != "D", True), pairs)
    assert changed[0]["D"] == scores[0]["D"]
    assert changed[0]["E"] != scores[0]["E"]


@pytest.mark.parametrize(
    ("won", "unusual", "billing", "outcome"),
    [
        (8, 0.05, 0.93, "continue"),
        (7, 0.05, 0.93, "change direction"),
        (10, 0.049, 0.93, "stop and rethink"),
        (10, 0.50, 0.59, "stop and rethink"),
    ],
)
def test_the_rule_matches_the_roadmap(won, unusual, billing, outcome):
    assert decide(won, unusual, billing) == outcome
