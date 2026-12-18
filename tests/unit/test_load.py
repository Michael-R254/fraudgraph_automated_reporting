import csv

import pandas as pd
import pytest

from fraudai.ingest.load import CLAIM_COLUMNS, PATIENT_COLUMNS, STAY_DATES, load

PATIENT = {"BeneID": "P1", "DOB": "1940-01-01", "DOD": "NA"}
CLAIM = {
    "ClaimID": "C1",
    "BeneID": "P1",
    "Provider": "PRV1",
    "ClaimStartDt": "2009-03-01",
    "ClaimEndDt": "2009-03-02",
    "InscClaimAmtReimbursed": "100",
}


def write(folder, kind, columns, rows, extra_lines=()):
    with (folder / f"Train_{kind}data-1.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, columns, restval="NA")
        writer.writeheader()
        writer.writerows(rows)
        csv.writer(file).writerows(extra_lines)


@pytest.fixture
def make(tmp_path):
    """Write three small files, then load them."""

    def build(patients=(PATIENT,), inpatient=(), outpatient=(), extra_lines=()):
        write(tmp_path, "Beneficiary", PATIENT_COLUMNS, patients)
        write(tmp_path, "Inpatient", CLAIM_COLUMNS + STAY_DATES, inpatient)
        write(tmp_path, "Outpatient", CLAIM_COLUMNS, outpatient, extra_lines)
        return load(tmp_path)

    return build


def test_good_rows_are_kept(make):
    data = make(inpatient=[CLAIM], outpatient=[CLAIM | {"ClaimID": "C2"}])
    assert list(data.claims["ClaimID"]) == ["C1", "C2"]
    assert list(data.claims["claim_type"]) == ["inpatient", "outpatient"]
    assert data.claims["InscClaimAmtReimbursed"].sum() == 200
    assert data.rejected.empty


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"ClaimID": "NA"}, "no claim ID"),
        ({"Provider": ""}, "no provider"),
        ({"BeneID": "P9"}, "patient missing, unknown or rejected"),
        ({"BeneID": "NA"}, "patient missing, unknown or rejected"),
        ({"ClaimStartDt": "01/03/2009"}, "start date missing or unreadable"),
        ({"ClaimEndDt": "2009-02-30"}, "end date missing or unreadable"),
        ({"ClaimEndDt": "2009-02-01"}, "ends before it starts"),
        ({"InscClaimAmtReimbursed": "lots"}, "amount missing, unreadable or negative"),
        ({"InscClaimAmtReimbursed": "-5"}, "amount missing, unreadable or negative"),
        ({"InscClaimAmtReimbursed": "inf"}, "amount missing, unreadable or negative"),
    ],
)
def test_bad_claims_are_rejected_with_the_reason(make, change, reason):
    data = make(outpatient=[CLAIM | change])
    assert data.claims.empty
    assert list(data.rejected["reason"]) == [reason]


def test_every_problem_in_a_row_is_listed(make):
    data = make(outpatient=[CLAIM | {"Provider": "NA", "InscClaimAmtReimbursed": "NA"}])
    assert data.rejected["reason"][0] == "no provider; amount missing, unreadable or negative"


def test_a_claim_id_repeated_across_files_is_kept_once(make):
    data = make(inpatient=[CLAIM], outpatient=[CLAIM])
    assert list(data.claims["claim_type"]) == ["inpatient"]
    assert list(data.rejected["reason"]) == ["repeated claim ID"]


def test_a_row_with_the_wrong_number_of_cells_is_listed(make):
    data = make(outpatient=[CLAIM], extra_lines=[["C2", "P1"]])
    assert len(data.claims) == 1
    assert list(data.rejected["line"]) == [3]
    assert data.rejected["reason"][0].startswith("has 2 cells")


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"DOB": "NA"}, "birth date missing or unreadable"),
        ({"DOD": "soon"}, "death date unreadable"),
        ({"DOD": "1939-01-01"}, "died before birth"),
    ],
)
def test_bad_patients_are_rejected_and_so_are_their_claims(make, change, reason):
    data = make(patients=[PATIENT | change], outpatient=[CLAIM])
    expected = [reason, "patient missing, unknown or rejected"]
    assert list(data.rejected["reason"]) == expected


def test_missing_physicians_stay_missing(make):
    data = make(outpatient=[CLAIM, CLAIM | {"ClaimID": "C2", "AttendingPhysician": "DR1"}])
    assert pd.isna(data.claims["AttendingPhysician"][0])
    assert data.claims["AttendingPhysician"][1] == "DR1"


def test_a_missing_column_stops_the_load(tmp_path):
    write(tmp_path, "Beneficiary", ["BeneID"], [{"BeneID": "P1"}])
    with pytest.raises(ValueError, match="missing columns"):
        load(tmp_path)


def test_a_missing_file_stops_the_load(tmp_path):
    with pytest.raises(FileNotFoundError):
        load(tmp_path)
