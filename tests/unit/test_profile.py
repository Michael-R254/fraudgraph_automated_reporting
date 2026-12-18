import pandas as pd
import pytest

from fraudai.ingest.load import DIAGNOSES, PHYSICIANS, PROCEDURES
from fraudai.ingest.profile import (
    home_area,
    patient_links,
    physician_links,
    repeat_gaps,
    shared_pairs,
)


def claims(*rows):
    """Each row: claim, provider, patient, start date, then any codes or physicians."""
    blank = dict.fromkeys(DIAGNOSES + PROCEDURES + PHYSICIANS)
    table = pd.DataFrame(
        [
            blank | {"ClaimID": c, "Provider": p, "BeneID": b, "ClaimStartDt": d} | extra
            for c, p, b, d, extra in rows
        ]
    )
    return table.assign(ClaimStartDt=pd.to_datetime(table["ClaimStartDt"]))


DAY = "2009-01-01"


def test_shared_patients_are_counted_once_each():
    # A and B share P1 and P2. P1 went to A twice, which must not count double.
    table = claims(
        ("C1", "A", "P1", DAY, {}),
        ("C2", "A", "P1", DAY, {}),
        ("C3", "B", "P1", DAY, {}),
        ("C4", "A", "P2", DAY, {}),
        ("C5", "B", "P2", DAY, {}),
        ("C6", "C", "P3", DAY, {}),
    )
    pairs = shared_pairs(patient_links(table))
    assert pairs.to_dict("records") == [{"Provider_a": "A", "Provider_b": "B", "shared": 2}]


def test_blank_physicians_never_connect_providers():
    table = claims(("C1", "A", "P1", DAY, {}), ("C2", "B", "P2", DAY, {}))
    assert shared_pairs(physician_links(table)).empty


def test_a_physician_in_different_roles_still_connects_providers():
    table = claims(
        ("C1", "A", "P1", DAY, {"AttendingPhysician": "DR1"}),
        ("C2", "B", "P2", DAY, {"OtherPhysician": "DR1"}),
    )
    assert shared_pairs(physician_links(table))["shared"].tolist() == [1]


def test_home_area_is_where_most_patients_live():
    table = claims(
        ("C1", "A", "P1", DAY, {}), ("C2", "A", "P2", DAY, {}), ("C3", "A", "P3", DAY, {})
    )
    patients = pd.DataFrame(
        {"BeneID": ["P1", "P2", "P3"], "State": ["1", "1", "2"], "County": ["10", "10", "10"]}
    )
    assert home_area(table, patients).loc["A"].tolist() == ["1", "10"]


@pytest.mark.parametrize(
    ("first", "second", "matches"),
    [
        ({DIAGNOSES[0]: "X"}, {DIAGNOSES[0]: "X"}, True),
        ({DIAGNOSES[0]: "X", DIAGNOSES[1]: "Y"}, {DIAGNOSES[0]: "Y", DIAGNOSES[1]: "X"}, True),
        ({DIAGNOSES[0]: "X"}, {DIAGNOSES[0]: "X", PROCEDURES[0]: "9"}, False),
        ({DIAGNOSES[0]: "X"}, {DIAGNOSES[0]: "Y"}, False),
        ({}, {}, False),  # two blanks are not a match
    ],
)
def test_repeats_need_exactly_the_same_codes(first, second, matches):
    table = claims(("C1", "A", "P1", DAY, first), ("C2", "B", "P1", "2009-01-04", second))
    repeats = repeat_gaps(table)
    assert len(repeats) == matches
    if matches:
        assert repeats.iloc[0].to_dict() == {
            "ClaimID": "C2",
            "Provider": "B",
            "days": 3,
            "same_provider": False,
        }


def test_the_same_codes_for_another_patient_are_not_a_repeat():
    code = {DIAGNOSES[0]: "X"}
    assert repeat_gaps(claims(("C1", "A", "P1", DAY, code), ("C2", "A", "P2", DAY, code))).empty
