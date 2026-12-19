import csv

import pandas as pd
import pytest

from fraudai.ingest.load import CLAIM_COLUMNS, LINK_COLUMNS, MOTOR, NUMBERS, load

CLAIM = dict.fromkeys(NUMBERS, "1") | {
    "ClaimID": "C1",
    "IDPH": "7",
    "ContractID": "7_1",
    "Garage": "Garage 1",
    "Broker": "Broker 1",
    "Coverage": "TPL",
    "Fuel": "Diesel",
    "Police": "No",
    "Policyholder": "Smith, Sam",
}
GARAGE = ("C1", "Garage", "Garage 1")


@pytest.fixture
def make(tmp_path):
    """Write a small claims file and links file, then load them."""

    def build(claims=(CLAIM,), links=(GARAGE,), extra_column=None):
        columns = [*CLAIM_COLUMNS, *([extra_column] if extra_column else [])]
        with (tmp_path / "x_claims.csv").open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, columns)
            writer.writeheader()
            writer.writerows(claims)
        with (tmp_path / "x_links.csv").open("w", newline="", encoding="utf-8") as file:
            csv.writer(file).writerows([LINK_COLUMNS, *links])
        return load("x", tmp_path)

    return build


def test_good_rows_are_kept(make):
    data = make(links=[GARAGE, ("C1", "Broker", "Broker 1"), ("C1", "Person", "Lee, Jo")])
    assert list(data.claims["ClaimID"]) == ["C1"]
    assert data.claims["ClaimAmountOrig"].sum() == 1
    assert len(data.links) == 3
    assert data.rejected.empty
    assert data.rows_read == {"x_claims.csv": 1, "x_links.csv": 3}


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"ClaimID": ""}, "ClaimID missing"),
        ({"IDPH": "NA"}, "IDPH missing"),
        ({"Garage": ""}, "Garage missing"),
        ({"ClaimAmountOrig": "lots"}, "ClaimAmountOrig missing, unreadable or negative"),
        ({"ClaimAmountOrig": "-5"}, "ClaimAmountOrig missing, unreadable or negative"),
        ({"ValueCar": "inf"}, "ValueCar missing, unreadable or negative"),
        ({"Police": "Maybe"}, "Police is not Yes or No"),
        ({"Police": ""}, "Police missing"),
        ({"IDPH": "", "ValueCar": ""}, "IDPH missing; ValueCar missing, unreadable or negative"),
    ],
)
def test_bad_claims_are_rejected_with_every_reason(make, change, reason):
    data = make(claims=[CLAIM | change], links=[])
    assert data.claims.empty
    assert list(data.rejected["reason"]) == [reason]


def test_a_repeated_claim_is_kept_once(make):
    data = make(claims=[CLAIM, CLAIM])
    assert len(data.claims) == 1
    assert data.rejected.to_dict("records") == [
        {"source_file": "x_claims.csv", "line": 3, "ClaimID": "C1", "reason": "repeated ClaimID"}
    ]


@pytest.mark.parametrize(
    ("link", "reason"),
    [
        (("C9", "Garage", "Garage 1"), "claim missing, unknown or rejected"),
        (("C1", "Vet", "Vet 1"), "unknown party type"),
        (("C1", "Person", ""), "party missing"),
        (("C1", "Garage", ""), "party missing"),
        (("C1", "Garage", "Garage 2"), "Garage differs from the claims file"),
        (("C1", "Policyholder", "Lee, Jo"), "Policyholder differs from the claims file"),
        (("C1", "Garage"), "has 2 cells, expected 3"),
        (GARAGE, "repeated link"),
    ],
)
def test_bad_links_are_rejected_with_the_reason(make, link, reason):
    data = make(links=[GARAGE, link])
    assert len(data.links) == 1
    assert list(data.rejected["reason"]) == [reason]


def test_links_to_a_rejected_claim_are_rejected_too(make):
    data = make(claims=[CLAIM | {"Garage": ""}])
    assert data.links.empty
    assert list(data.rejected["source_file"]) == ["x_claims.csv", "x_links.csv"]


def test_a_missing_broker_stays_missing_and_cannot_come_from_a_link(make):
    claim = CLAIM | {"Broker": ""}
    data = make(claims=[claim], links=[("C1", "Broker", "Broker 1"), ("C1", "Broker", "NA")])
    assert pd.isna(data.claims["Broker"][0])
    assert data.links.empty
    assert list(data.rejected["reason"]) == [
        "Broker differs from the claims file",
        "party missing",
    ]


def test_two_policyholders_with_one_name_stay_separate(make):
    claims = [CLAIM, CLAIM | {"ClaimID": "C2", "IDPH": "8"}]
    links = [(c, "Policyholder", "Smith, Sam") for c in ("C1", "C2")]
    data = make(claims, links)
    assert list(data.links["party"]) == ["7", "8"]
    assert "Policyholder" not in data.claims


def test_people_are_numbered_the_same_way_whatever_the_row_order(make):
    claims = [CLAIM, CLAIM | {"ClaimID": "C2"}]
    links = [("C1", "Person", "Lee, Jo"), ("C1", "Person", "Ash, Di"), ("C2", "Person", "Lee, Jo")]
    data = make(claims, links)
    assert list(data.links["party"]) == ["Person 0002", "Person 0001", "Person 0002"]
    assert list(make(claims, links[::-1]).links["party"]) == list(data.links["party"])[::-1]


@pytest.mark.parametrize("kind", ["Garage", "Broker"])
def test_named_garages_and_brokers_get_codes_in_both_tables(make, kind):
    parties = [f"{kind} 1", "Happycar", "Auto Otto", "Happycar"]
    claims = [CLAIM | {"ClaimID": f"C{n}", kind: party} for n, party in enumerate(parties)]
    data = make(claims, [(f"C{n}", kind, party) for n, party in enumerate(parties)])
    expected = [f"{kind} 1", f"{kind} N02", f"{kind} N01", f"{kind} N02"]
    assert list(data.claims[kind]) == list(data.links["party"]) == expected


@pytest.mark.parametrize("column", ["AgePHOrig", "GenderPH", "Lambda"])
def test_age_gender_and_simulator_settings_are_not_passed_on(make, column):
    data = make(claims=[CLAIM | {column: "1"}], extra_column=column)
    assert column not in data.claims


# The data is not in Git, so this only runs on a computer that has made it.
@pytest.mark.skipif(not MOTOR.exists(), reason="run simulator/make_data.py first")
@pytest.mark.parametrize(("seed", "claims", "links"), [(46, 7318, 31010), (49, 7364, 31166)])
def test_real_counts_match_the_spec(seed, claims, links):
    network, no_network = load(f"{seed}_network"), load(f"{seed}_no_network")
    assert (len(network.claims), len(network.links)) == (claims, links)
    assert network.rejected.empty
    coded = r"\d+|(Person|Garage|Broker) N?\d+"
    assert network.links["party"].str.fullmatch(coded).all()
    for kind, total in (("Garage", 300), ("Broker", 100)):
        assert network.claims[kind].dropna().str.fullmatch(coded).all()
        assert network.claims[kind].nunique() == total  # no two were joined
    for a, b in ((network.claims, no_network.claims), (network.links, no_network.links)):
        pd.testing.assert_frame_equal(a.drop(columns="source_file"), b.drop(columns="source_file"))
