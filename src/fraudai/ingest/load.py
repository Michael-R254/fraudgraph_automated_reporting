"""Reads the claims and links files, and lists every rejected row with its reasons.

A file with any column we do not recognise is refused, because it could hold the answers.

Run it:  uv run python -m fraudai.ingest.load
"""

import csv
import re
from pathlib import Path
from typing import NamedTuple

import pandas as pd

from fraudai.settings import ROOT, load_settings

MOTOR = ROOT / "data" / "raw" / "motor"

TEXT = ["ClaimID", "IDPH", "ContractID", "Garage", "Coverage", "Fuel", "Police"]
MAY_BE_BLANK = ["Broker", "Expert"]
NUMBERS = [
    "ClaimAmountOrig",
    "ClaimAgeOrig",
    "ClaimDate",
    "nPersons",
    "NrContractsPH",
    "ExpPH",
    "ExpPHContracts",
    "BonusMalus",
    "AgeCar",
    "ValueCar",
    "OrigValueCar",
    "NClaims",
]
# Used only to check the links file, then dropped. IDPH says who the policyholder is.
NAME = "Policyholder"
# Known, but never passed on. docs/data-notes.md says why.
LEFT_OUT = {
    *("AgePH", "AgePHOrig", "AgePHScaled", "AgePHBin", "GenderPH"),  # age and gender
    *("Lambda", "RateNrContracts", "nodeID"),  # simulator internals
    *("ClaimAmount", "ClaimAge", "ValueCarScaled", "AgeCarScaled", "AgeCarBin", "BonusMalusBin"),
    *("Rule1", "Rule2", "Rule3", "Investigated", "TimeSinceClaim"),  # can be worked out again
}
CLAIM_COLUMNS = [*TEXT, *MAY_BE_BLANK, *NUMBERS, NAME]
LINK_COLUMNS = ["ClaimID", "party_type", "party"]


class Loaded(NamedTuple):
    claims: pd.DataFrame
    links: pd.DataFrame  # everyone and every business appears by ID or number, never by name
    rejected: pd.DataFrame  # source_file, line, ClaimID, reason
    rows_read: dict[str, int]  # file name -> rows, not counting the header


def _read(path: Path, columns: list[str], left_out: set[str] = frozenset()):
    """Read one file as text. Blank and NA cells become missing values."""
    name, rows, rejected, count = path.name, [], [], 0
    with path.open(newline="", encoding="utf-8") as file:
        reader = csv.reader(file, strict=True)
        header = next(reader, [])
        if unknown := sorted(set(header) - set(columns) - left_out):
            raise ValueError(f"{name} refused. Unknown columns could hold the answers: {unknown}")
        if len(header) != len(set(header)):
            raise ValueError(f"{name} refused. It has two columns with the same name")
        if missing := [c for c in columns if c not in header]:
            raise ValueError(f"{name} refused. Missing columns: {missing}")
        wanted = [header.index(c) for c in columns]
        for row in reader:
            count += 1
            if len(row) != len(header):
                reason = f"has {len(row)} cells, expected {len(header)}"
                rejected.append({"source_file": name, "line": reader.line_num, "reason": reason})
                continue
            cells = [None if row[i].strip() in ("", "NA") else row[i].strip() for i in wanted]
            rows.append([name, reader.line_num, *cells])
    frame = pd.DataFrame(rows, columns=["source_file", "line", *columns], dtype=object)
    return frame, rejected, count


def _split(frame: pd.DataFrame, problems: dict[str, pd.Series]):
    """Separate good rows from bad ones. A bad row lists every problem it has."""
    reason = pd.Series("", index=frame.index, dtype=object)
    for text, is_bad in problems.items():
        reason[is_bad] = reason[is_bad] + text + "; "
    bad = reason != ""
    rejected = frame.loc[bad, ["source_file", "line", "ClaimID"]]
    rejected = rejected.assign(reason=reason[bad].str.removesuffix("; "))
    return frame[~bad].reset_index(drop=True), rejected.to_dict("records")


def load(dataset: str, folder: Path = MOTOR) -> Loaded:
    """Load one dataset, such as "46_network"."""
    claims_file, links_file = (folder / f"{dataset}_{what}.csv" for what in ("claims", "links"))
    claims, bad_claims, claims_read = _read(claims_file, CLAIM_COLUMNS, LEFT_OUT)
    links, bad_links, links_read = _read(links_file, LINK_COLUMNS)
    rejected = bad_claims + bad_links

    claims[NUMBERS] = claims[NUMBERS].apply(pd.to_numeric, errors="coerce")
    problems = {f"{c} missing": claims[c].isna() for c in [*TEXT, NAME]}
    problems |= {
        f"{c} missing, unreadable or negative": ~claims[c].between(0, float("inf"), "left")
        for c in NUMBERS
    }
    problems["Police is not Yes or No"] = ~claims["Police"].isin(["Yes", "No", None])
    problems["repeated ClaimID"] = claims["ClaimID"].notna() & claims["ClaimID"].duplicated()
    claims, bad = _split(claims, problems)
    rejected += bad

    by_id = claims.set_index("ClaimID")
    known = links["ClaimID"].isin(by_id.index)
    problems = {
        "claim missing, unknown or rejected": ~known,
        "unknown party type": ~links["party_type"].isin(["Garage", "Broker", "Person", NAME]),
        "party missing": links["party"].isna(),
        "repeated link": links.duplicated(LINK_COLUMNS),
    }
    for kind in ("Garage", "Broker", NAME):
        in_claims = links["ClaimID"].map(by_id[kind])
        # A claim with no broker in the claims file must not gain one here.
        differs = (links["party"] != in_claims) & links["party"].notna()
        problems[f"{kind} differs from the claims file"] = (
            known & (links["party_type"] == kind) & differs
        )
    links, bad = _split(links, problems)
    rejected += bad

    # Some policyholders share a name, so use their ID instead.
    is_policyholder = links["party_type"] == NAME
    links.loc[is_policyholder, "party"] = links["ClaimID"].map(by_id["IDPH"])
    # Other people have only a name, so number them in name order and drop the names.
    is_person = links["party_type"] == "Person"
    names = sorted(links.loc[is_person, "party"].unique())
    numbers = {name: f"Person {n:04}" for n, name in enumerate(names, start=1)}
    links.loc[is_person, "party"] = links["party"].map(numbers)
    # Most garages and brokers are already numbered. Give the named ones a code, such as Garage N01.
    for kind in ("Garage", "Broker"):
        used = claims[kind].dropna().unique()
        names = sorted(name for name in used if not re.fullmatch(rf"{kind} \d+", name))
        codes = {name: f"{kind} N{n:02}" for n, name in enumerate(names, start=1)}
        claims[kind] = claims[kind].replace(codes)
        is_kind = links["party_type"] == kind
        links.loc[is_kind, "party"] = links["party"].replace(codes)

    report = pd.DataFrame(rejected, columns=["source_file", "line", "ClaimID", "reason"])
    rows_read = {claims_file.name: claims_read, links_file.name: links_read}
    return Loaded(claims.drop(columns=NAME), links, report, rows_read)


def main() -> None:
    seed = load_settings().development_seed
    reports = []
    for kind in ("network", "no_network"):
        data = load(f"{seed}_{kind}")
        reports.append(data.rejected)
        for name, count in data.rows_read.items():
            print(f"{name}: {count:,} rows read")
        print(f"  Kept {len(data.claims):,} claims and {len(data.links):,} links")
    rejected = pd.concat(reports)
    output = ROOT / "data" / "processed" / "motor_rejected_rows.csv"
    rejected.to_csv(output, index=False)
    print(f"Rejected: {len(rejected):,} rows, listed in {output.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
