"""Reads the patient and claims files, and lists every rejected row with its reasons.

Run it:  uv run python -m fraudai.ingest.load
"""

import csv
from pathlib import Path
from typing import NamedTuple

import pandas as pd

from fraudai.settings import ROOT

PHYSICIANS = ["AttendingPhysician", "OperatingPhysician", "OtherPhysician"]
DIAGNOSES = [f"ClmDiagnosisCode_{n}" for n in range(1, 11)]
PROCEDURES = [f"ClmProcedureCode_{n}" for n in range(1, 7)]
CONDITIONS = [
    f"ChronicCond_{name}"
    for name in (
        "Alzheimer",
        "Heartfailure",
        "KidneyDisease",
        "Cancer",
        "ObstrPulmonary",
        "Depression",
        "Diabetes",
        "IschemicHeart",
        "Osteoporasis",  # spelt this way in the file
        "rheumatoidarthritis",
        "stroke",
    )
]
PATIENT_COLUMNS = ["BeneID", "DOB", "DOD", "State", "County", "RenalDiseaseIndicator", *CONDITIONS]
CLAIM_COLUMNS = [
    "ClaimID",
    "BeneID",
    "Provider",
    "ClaimStartDt",
    "ClaimEndDt",
    "InscClaimAmtReimbursed",
    *PHYSICIANS,
    *DIAGNOSES,
    *PROCEDURES,
]
STAY_DATES = ["AdmissionDt", "DischargeDt"]


class Loaded(NamedTuple):
    patients: pd.DataFrame
    claims: pd.DataFrame
    rejected: pd.DataFrame  # source_file, line, id, reason
    rows_read: dict[str, int]  # file name -> rows, not counting the header


def _read(folder: Path, pattern: str, columns: list[str]) -> tuple[pd.DataFrame, list[dict], int]:
    """Read one file as text. Blank and NA cells become missing values."""
    paths = list(folder.glob(pattern))
    if len(paths) != 1:
        raise FileNotFoundError(f"expected one {pattern} in {folder}, found {len(paths)}")
    name = paths[0].name
    rows, rejected, count = [], [], 0
    with paths[0].open(newline="", encoding="utf-8") as file:
        reader = csv.reader(file, strict=True)
        header = next(reader, [])
        if missing := [c for c in columns if c not in header]:
            raise ValueError(f"{name} is missing columns: {missing}")
        wanted = [header.index(c) for c in columns]
        for row in reader:
            count += 1
            if len(row) != len(header):
                reason = f"has {len(row)} cells, expected {len(header)}"
                rejected.append(
                    {"source_file": name, "line": reader.line_num, "id": None, "reason": reason}
                )
                continue
            cells = [None if row[i].strip() in ("", "NA") else row[i].strip() for i in wanted]
            rows.append([name, reader.line_num, *cells])
    return pd.DataFrame(rows, columns=["source_file", "line", *columns]), rejected, count


def _split(frame: pd.DataFrame, id_column: str, problems: dict[str, pd.Series]):
    """Separate good rows from bad ones. A bad row lists every problem it has."""
    reason = pd.Series("", index=frame.index, dtype=object)
    for text, is_bad in problems.items():
        reason[is_bad] = reason[is_bad] + text + "; "
    bad = reason != ""
    rejected = frame.loc[bad, ["source_file", "line", id_column]].rename(columns={id_column: "id"})
    rejected["reason"] = reason[bad].str.removesuffix("; ")
    return frame[~bad].reset_index(drop=True), rejected.to_dict("records")


def _date(text: pd.Series) -> pd.Series:
    """Turn YYYY-MM-DD text into dates. Anything else becomes missing."""
    return pd.to_datetime(text, format="%Y-%m-%d", errors="coerce")


def load(folder: Path = ROOT / "data" / "raw") -> Loaded:
    raw, rejected, rows_read = {}, [], {}
    for kind, columns in {
        "Beneficiary": PATIENT_COLUMNS,
        "Inpatient": CLAIM_COLUMNS + STAY_DATES,
        "Outpatient": CLAIM_COLUMNS,
    }.items():
        pattern = f"Train_{kind}data-*.csv"
        raw[kind], bad, count = _read(folder, pattern, columns)
        rejected += bad
        rows_read[kind] = count

    patients = raw["Beneficiary"]
    born, died = _date(patients["DOB"]), _date(patients["DOD"])
    patients, bad = _split(
        patients.assign(DOB=born, DOD=died),
        "BeneID",
        {
            "no patient ID": patients["BeneID"].isna(),
            "repeated patient ID": patients["BeneID"].notna() & patients["BeneID"].duplicated(),
            "birth date missing or unreadable": born.isna(),
            "death date unreadable": patients["DOD"].notna() & died.isna(),
            "died before birth": died < born,
        },
    )
    rejected += bad

    claims = pd.concat(
        [
            raw["Inpatient"].assign(claim_type="inpatient"),
            raw["Outpatient"].assign(claim_type="outpatient"),
        ],
        ignore_index=True,
    )
    start, end = _date(claims["ClaimStartDt"]), _date(claims["ClaimEndDt"])
    amount = pd.to_numeric(claims["InscClaimAmtReimbursed"], errors="coerce")
    claims, bad = _split(
        claims.assign(
            ClaimStartDt=start,
            ClaimEndDt=end,
            InscClaimAmtReimbursed=amount,
            AdmissionDt=_date(claims["AdmissionDt"]),
            DischargeDt=_date(claims["DischargeDt"]),
        ),
        "ClaimID",
        {
            "no claim ID": claims["ClaimID"].isna(),
            "repeated claim ID": claims["ClaimID"].notna() & claims["ClaimID"].duplicated(),
            "no provider": claims["Provider"].isna(),
            "patient missing, unknown or rejected": ~claims["BeneID"].isin(patients["BeneID"]),
            "start date missing or unreadable": start.isna(),
            "end date missing or unreadable": end.isna(),
            "ends before it starts": end < start,
            "amount missing, unreadable or negative": ~amount.between(0, float("inf"), "left"),
        },
    )
    rejected += bad

    report = pd.DataFrame(rejected, columns=["source_file", "line", "id", "reason"])
    return Loaded(patients, claims, report, rows_read)


def main() -> None:
    data = load()
    output = ROOT / "data" / "processed" / "rejected_rows.csv"
    data.rejected.to_csv(output, index=False)
    for kind, count in data.rows_read.items():
        print(f"{kind}: {count:,} rows read")
    print(f"Kept: {len(data.patients):,} patients and {len(data.claims):,} claims")
    print(f"Rejected: {len(data.rejected):,} rows, listed in {output.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
