"""Turns one saved evidence pack into reports for three readers (decisions 40 and 42).

They add no facts of their own. Everything shown comes from the pack, or from the record of the
run in the auditor report, apart from fixed wording.

Make all three (Postgres must be running):
    uv run python -m fraudai.reports.render 21 46_network/2692_11

Add --no-llm to leave out the summary.
"""

import re
import sys
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

import psycopg
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from psycopg.rows import dict_row

from fraudai.audit.decisions import history
from fraudai.audit.store import read_pack
from fraudai.db import connect_postgres
from fraudai.evidence.pack import LockedPack
from fraudai.reports import llm
from fraudai.reports.check import check, check_page, omissions, shown
from fraudai.reports.findings import pointing_away, s2_triggers, together
from fraudai.reports.llm import (
    FAILED,
    NO_SUMMARY,
    OFF,
    Summary,
    log_verification,
    summarise,
    template_lines,
)
from fraudai.settings import ROOT
from fraudai.signals import COULD_NOT_CHECK, FLAGGED

OUTPUT = ROOT / "output" / "reports"
KINDS = ("investigator", "handler", "auditor")
GENERIC = "generic"  # only for the reader test (decision 51), so main does not make it
MAIN_FACTS = {"Claim amount", "Car value", "Type of cover", "Garage", "Broker"}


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
    # Rows that say exactly the same thing become one row listing every claim, so a busy garage
    # is not repeated line after line. A claim linked in a different way keeps its own row.
    grouped = {}
    for found in rows.values():
        same = (tuple(found["ids"]), tuple(found["through"]), found["known"])
        group = grouped.setdefault(
            same,
            {
                "ids": found["ids"],
                "through": found["through"],
                "known": found["known"],
                "claims": [],
            },
        )
        group["claims"].append(found["claim"])
    return list(grouped.values())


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
        shares_people, few_connections = s2_triggers(signals["S2"])
        if shares_people:
            add("Ask how the people named on this claim know each other.", "S2")
        if few_connections:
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


def next_actions(pack: dict, main_facts: list[dict], raised: list[dict]) -> list[dict]:
    """What a claims handler should do now: a fixed rule, agreed in decision 42."""

    def having(status: str) -> list[str]:
        return [signal["id"] for signal in pack["signals"] if signal["status"] == status]

    if flagged := having(FLAGGED):
        text = "Pass this claim to an investigator, with the investigator report."
        actions = [{"text": text, "ids": flagged}]
    else:
        text = (
            "Check the details listed below against the claim form. "
            "Pass the claim to an investigator only if something does not match."
        )
        actions = [{"text": text, "ids": [item["id"] for item in main_facts + raised]}]
    if unchecked := having(COULD_NOT_CHECK):
        text = "Find the missing details, so that the remaining signals can be checked."
        actions.append({"text": text, "ids": unchecked})
    return actions


def passes(lines: Sequence[str], pack: dict) -> bool:
    text = "\n".join(lines)
    return not check(text, pack) and not omissions(text, pack)


def report(
    kind: str,
    locked: LockedPack,
    run: dict | None = None,
    summary: Summary = NO_SUMMARY,
    decisions: list[dict] | None = None,
) -> str:
    """One report as a web page. A pack changed after locking is refused."""
    if kind not in (*KINDS, GENERIC):
        raise ValueError(f"there is no {kind} report")
    if kind == "auditor" and run is None:
        raise ValueError("the auditor report needs the record of the run")
    # An empty list means none were made. None means nobody looked, which must not look the same.
    if kind == "auditor" and decisions is None:
        raise ValueError("the auditor report needs the decisions, even if there are none")
    pack = locked.read()
    signals = {signal["id"]: signal for signal in pack["signals"]}
    main_facts = [fact for fact in pack["claim"] if fact["name"] in MAIN_FACTS]
    raised = [reason for reason in pack["reasons"] if reason["push"] > 0]
    # Checked again here, so no caller can show a summary that did not pass.
    if summary.lines and not passes(summary.lines, pack):
        summary = summary._replace(status=FAILED, lines=())
    # If the LLM was asked and failed, code words the same items (decision 60). It is checked too.
    by_code = []
    if not summary.lines and summary.status != OFF:
        worded = template_lines(pack)
        by_code = worded if passes(worded, pack) else []
    page = PAGES.get_template(f"{kind}.html").render(
        kind=kind,
        locked=locked,
        pack=pack,
        run=run,
        summary=summary,
        by_code=by_code,
        decisions=decisions,
        claim=pack["claim"][0]["value"],
        ranking={fact["id"]: fact["value"] for fact in pack["ranking"]},
        flagged=any(signal["status"] == FLAGGED for signal in pack["signals"]),
        connections=connections(signals),
        unlinked=[s for s in pack["signals"][:3] if s["status"] == COULD_NOT_CHECK],
        together=together(pack),
        pointing_away=pointing_away(pack),
        checks=suggested_checks(pack, signals),
        main_facts=main_facts,
        raised=raised,
        actions=next_actions(pack, main_facts, raised),
    )
    if wrong := check_page(page, pack):
        raise ValueError(f"the page does not match its pack: {'; '.join(wrong)}")
    return page


def read_run(connection: psycopg.Connection, run_id: int) -> dict:
    """The saved record of a run. It is here, not in audit/store.py, because a change to that
    file would stop earlier runs from being rebuilt."""
    with connection.cursor(row_factory=dict_row) as cursor:
        found = cursor.execute(
            "SELECT run_id, dataset, data_fingerprint, answers_fingerprint, settings,"
            " code_version, unsaved_code,"
            " to_char(created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI') || ' UTC' AS saved"
            " FROM runs WHERE run_id = %s",
            (run_id,),
        ).fetchone()
    if found is None:
        raise LookupError(f"there is no run {run_id}")
    return found


def save(
    locked: LockedPack,
    folder: Path = OUTPUT,
    kind: str = "investigator",
    run: dict | None = None,
    summary: Summary = NO_SUMMARY,
    decisions: list[dict] | None = None,
) -> Path:
    # The ID becomes a file name, so it must not be able to point at another folder.
    if not re.fullmatch(r"\w+/\w+", locked.pack_id):
        raise ValueError("the pack ID is not a dataset and a claim")
    page = report(kind, locked, run, summary, decisions)
    # Two runs can share a pack, so the auditor report also needs the run in its name.
    ending = f"run{run['run_id']}_auditor" if kind == "auditor" else kind
    name = f"{locked.pack_id.replace('/', '_')}_v{locked.version}_{ending}.html"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text(page, encoding="utf-8")
    return folder / name


def main() -> None:
    if len(sys.argv) not in (3, 4) or sys.argv[3:] not in ([], ["--no-llm"]):
        raise SystemExit("Give a run and a pack, such as: 21 46_network/2692_11")
    with connect_postgres() as connection:
        locked = read_pack(connection, int(sys.argv[1]), sys.argv[2])
        run = read_run(connection, int(sys.argv[1]))
        decisions = history(connection, int(sys.argv[1]), sys.argv[2])
    # One summary for all three, so the readers are told the same thing.
    summary = NO_SUMMARY if sys.argv[3:] else summarise(locked.read())
    if summary.trail and not log_verification(locked, run["run_id"], summary, llm.LOG):
        print("The verification log could not be saved.")
    print(f"Summary: {summary.status}. The data is simulated. Reports saved to:")
    for kind in KINDS:
        saved = save(locked, kind=kind, run=run, summary=summary, decisions=decisions)
        print(f"  {saved.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
