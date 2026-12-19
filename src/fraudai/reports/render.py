"""Turns one saved evidence pack into a report a person can read (decision 40).

It adds no facts of its own. Everything shown comes from the pack, apart from fixed wording.

Run it (Postgres must be running):
    uv run python -m fraudai.reports.render 1 46_network/2692_11
"""

import re
import sys
from collections import Counter
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from fraudai.audit.store import read_pack
from fraudai.db import connect_postgres
from fraudai.evidence.pack import LockedPack
from fraudai.settings import ROOT
from fraudai.signals import COULD_NOT_CHECK, FLAGGED

OUTPUT = ROOT / "output" / "reports"


def shown(value) -> str:
    """Numbers as a person would write them. A missing value is said to be missing."""
    if value is None:
        return "None recorded"
    return f"{value:,.2f}" if isinstance(value, float) else str(value)


# autoescape turns characters such as < into harmless text, so data can never act as code.
# StrictUndefined stops with an error if the template asks for a fact the pack does not have.
PAGES = Environment(
    loader=FileSystemLoader(ROOT / "templates"), autoescape=True, undefined=StrictUndefined
)
PAGES.filters["shown"] = shown


def connections(signals: dict[str, dict]) -> list[dict]:
    """One row for each claim behind a signal. Confirmed cases come first."""
    rows = {}

    def row(claim: str, signal: str, through: list[str]) -> dict:
        found = rows.setdefault(claim, {"claim": claim, "ids": [], "through": [], "known": ""})
        found["ids"].append(signal)
        found["through"] += [party for party in through if party not in found["through"]]
        return found

    for case in signals["S1"]["evidence"]["confirmed"]:
        row(case["claim"], "S1", [p["id"] for p in case["through"]])["known"] = (
            "Confirmed in the simulated data"
        )
    for other in signals["S2"]["evidence"]["through_people"]:
        row(other["claim"], "S2", other["people"])
    for earlier in signals["S3"]["evidence"]["earlier"]:
        when = f"Same policy, {earlier['years_before']:.2f} years before"
        row(earlier["claim"], "S3", [when])
    for found in rows.values():
        found["known"] = found["known"] or "Not confirmed, or not checked yet"
    return list(rows.values())


def suggested_checks(pack: dict, signals: dict[str, dict]) -> list[dict]:
    """Fixed sentences, chosen by the signals. Only IDs and counts from the pack are filled in."""
    checks = []

    def add(text: str, *ids: str) -> None:
        checks.append({"text": text, "ids": ids})

    def flagged(signal: str) -> bool:
        return signals[signal]["status"] == FLAGGED

    if flagged("S1"):
        cases = signals["S1"]["evidence"]["confirmed"]
        links = Counter(party["id"] for case in cases for party in case["through"])
        party, count = min(links.items(), key=lambda link: (-link[1], link[0]))
        add(
            f"Find out how {party} came to be on this claim. "
            f"It links to {count} of the {len(cases)} confirmed claims.",
            "S1",
        )
    if flagged("S2"):
        evidence = signals["S2"]["evidence"]
        if evidence["through_people"]:
            add("Ask how the people named on this claim know each other.", "S2")
        if evidence["total"] < evidence["usual_total"]:
            add("Check that everyone involved is named on the claim form.", "S2")
    if flagged("S3"):
        earlier = ", ".join(e["claim"] for e in signals["S3"]["evidence"]["earlier"])
        add(f"Compare the damage with the earlier claims on this policy: {earlier}.", "S3")
    if flagged("S4"):
        add("Ask for the repair estimate, and check how the car was valued.", "S4")
    if unchecked := [key for key, s in signals.items() if s["status"] == COULD_NOT_CHECK]:
        add("Find the missing details, so that the remaining signals can be checked.", *unchecked)
    reasons = [r["id"] for r in pack["reasons"]]
    if reasons:
        add("Check the details that moved the score against the claim form.", *reasons)
    return checks


def investigator(locked: LockedPack) -> str:
    """The investigator report as one web page. A pack changed after locking is refused."""
    pack = locked.read()
    signals = {signal["id"]: signal for signal in pack["signals"]}
    ranking = {fact["id"]: fact["value"] for fact in pack["ranking"]}
    return PAGES.get_template("investigator.html").render(
        locked=locked,
        pack=pack,
        claim=pack["claim"][0]["value"],
        place=ranking["K1"],
        total=f"{ranking['K3']:,}",
        sent=ranking["K4"],
        flagged=any(signal["status"] == FLAGGED for signal in pack["signals"]),
        connections=connections(signals),
        checks=suggested_checks(pack, signals),
    )


def save(locked: LockedPack, folder: Path = OUTPUT) -> Path:
    # The ID becomes a file name, so it must not be able to point at another folder.
    if not re.fullmatch(r"\w+/\w+", locked.pack_id):
        raise ValueError("the pack ID is not a dataset and a claim")
    name = f"{locked.pack_id.replace('/', '_')}_v{locked.version}_investigator.html"
    page = investigator(locked)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text(page, encoding="utf-8")
    return folder / name


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit("Give a run and a pack, such as: 1 46_network/2692_11")
    with connect_postgres() as connection:
        locked = read_pack(connection, int(sys.argv[1]), sys.argv[2])
    print(f"Report saved to {save(locked).relative_to(ROOT)}. The data is simulated.")


if __name__ == "__main__":
    main()
