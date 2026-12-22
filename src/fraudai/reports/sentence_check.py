"""The hand check of LLM sentences, task 8.3 (decision 49). Code makes the sheet; a person judges.

1. Make summaries for random claims, and the sheet (Ollama and Postgres must be running):
       uv run python -m fraudai.reports.sentence_check make 104 105
2. Fill in the sheet in Excel, and save it as CSV in the same place.
3. Count the answers:
       uv run python -m fraudai.reports.sentence_check score
   or, for the assistant's check (not a hand check):
       uv run python -m fraudai.reports.sentence_check score sheet_assistant.csv
"""

import csv
import json
import random
import sys
from collections import Counter
from pathlib import Path

from fraudai.audit.store import read_pack
from fraudai.db import connect_postgres
from fraudai.evidence.pack import LockedPack
from fraudai.reports.llm import UNREACHABLE, WRITTEN, plan, summarise
from fraudai.settings import ROOT, load_settings

FOLDER = ROOT / "output" / "sentence_check"
SKIP_TOP = 20  # an assistant read the top 20 of each list in stage 6
FEWEST_SUMMARIES, FEWEST_SENTENCES = 20, 100  # from SPEC.md
VERDICTS = ("supported", "partly", "not supported")
TARGET = 0.95  # share marked "supported", from SPEC.md
COLUMNS = [
    "number", "dataset", "run", "claim", "sentence", "evidence_id",
    "evidence_from_the_locked_pack", "supported", "adds_something", "note",
]  # fmt: skip


def place(locked: LockedPack) -> int:
    return locked.read()["ranking"][0]["value"]  # K1, the place on the list


def choose(runs: list[list[LockedPack]], seed: int) -> list[LockedPack]:
    """Each run's packs below the top 20 in a fixed random order, taking from each run in turn."""
    shuffled = []
    for packs in runs:
        below = sorted((p for p in packs if place(p) > SKIP_TOP), key=lambda p: p.pack_id)
        random.Random(seed).shuffle(below)
        shuffled.append(below)
    return [pack for group in zip(*shuffled, strict=False) for pack in group]


def make(order: list[LockedPack], run_of: dict[str, int], summarise=summarise):
    """Summaries in the agreed order, until there are enough. Gives (records, sheet rows)."""
    records, rows, written = [], [], 0
    for locked in order:
        if written >= FEWEST_SUMMARIES and len(rows) >= FEWEST_SENTENCES:
            break
        pack = locked.read()
        summary = summarise(pack)
        if summary.status == UNREACHABLE:
            raise SystemExit("Ollama is not answering, or the model is not downloaded")
        records.append({"pack": locked.pack_id, "run": run_of[locked.pack_id], **summary._asdict()})
        if summary.status != WRITTEN:
            continue  # blocked by the checker, so a reader would see no sentence
        written += 1
        dataset, claim = locked.pack_id.split("/")
        # The lines are in the same order as the items code chose for them.
        for line, (evidence_id, evidence) in zip(summary.lines, plan(pack).values(), strict=True):
            sentence = line.removesuffix(f" [{evidence_id}]")
            rows.append({
                "number": len(rows) + 1, "dataset": dataset, "run": run_of[locked.pack_id],
                "claim": claim, "sentence": sentence, "evidence_id": evidence_id,
                "evidence_from_the_locked_pack": evidence,
                "supported": "", "adds_something": "", "note": "",
            })  # fmt: skip
    if written < FEWEST_SUMMARIES or len(rows) < FEWEST_SENTENCES:
        raise SystemExit(f"Only {written} summaries and {len(rows)} sentences could be made")
    return records, rows


def read_sheet(path: Path) -> list[dict]:
    """The sheet as the reader saved it. Excel may save it in either of two encodings."""
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            with path.open(encoding=encoding, newline="") as file:
                return list(csv.DictReader(file))
        except UnicodeDecodeError:
            continue
    raise SystemExit(f"{path.name} could not be read. Save it as CSV from Excel")


def score(rows: list[dict], made: list[dict]) -> dict:
    """Count the reader's answers. Refuses a missing answer or a sentence that has changed."""
    if [(r["number"], r["sentence"]) for r in rows] != [
        (str(m["number"]), m["sentence"]) for m in made
    ]:
        raise ValueError("the sheet's sentences are not the ones that were made")
    problems = []
    for row in rows:
        verdict, adds = row["supported"].strip().lower(), row["adds_something"].strip().lower()
        if verdict not in VERDICTS or adds not in ("yes", "no"):
            problems.append(row["number"])
        row["supported"], row["adds_something"] = verdict, adds
    if problems:
        raise ValueError(f"rows without a valid answer: {', '.join(problems)}")
    result = {"total": len(rows), "summaries": len({(r["run"], r["claim"]) for r in rows})}
    for dataset in sorted({r["dataset"] for r in rows}):
        part = [r for r in rows if r["dataset"] == dataset]
        result[dataset] = Counter(r["supported"] for r in part)
    counts = Counter(r["supported"] for r in rows)
    result["supported"] = counts["supported"] / len(rows)
    result["counts"] = counts
    result["adds_something"] = sum(r["adds_something"] == "yes" for r in rows) / len(rows)
    result["passed"] = result["supported"] >= TARGET
    result["not_fully_supported"] = [r for r in rows if r["supported"] != "supported"]
    return result


def main() -> None:
    if sys.argv[1:2] == ["make"] and len(sys.argv) == 4:
        runs = [int(run) for run in sys.argv[2:]]
        with connect_postgres() as connection:
            connection.read_only = True
            packs, run_of = [], {}
            for run_id in runs:
                ids = connection.execute(
                    "SELECT pack_id FROM run_packs WHERE run_id = %s", (run_id,)
                ).fetchall()
                packs.append([read_pack(connection, run_id, pack_id) for (pack_id,) in ids])
                run_of |= {pack_id: run_id for (pack_id,) in ids}
        # Never replace a sheet that may already hold the reader's answers.
        if (FOLDER / "sheet.csv").exists():
            raise SystemExit("The sheet exists already. It may hold answers, so it is kept")
        records, rows = make(choose(packs, load_settings().random_seed), run_of)
        FOLDER.mkdir(parents=True, exist_ok=True)
        with (FOLDER / "sheet.csv").open("x", encoding="utf-8-sig", newline="") as sheet:
            writer = csv.DictWriter(sheet, COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
        made = {"summaries": records, "sentences": rows}
        (FOLDER / "made.json").write_text(json.dumps(made, indent=1), encoding="utf-8")
        blocked = sum(r["status"] != WRITTEN for r in records)
        print(
            f"{len(records)} claims tried, {blocked} summaries blocked by the checker, "
            f"{len(rows)} sentences to check. The data is simulated.\n"
            f"Open {(FOLDER / 'sheet.csv').relative_to(ROOT)} in Excel."
        )
    elif sys.argv[1:2] == ["score"] and len(sys.argv) <= 3:
        # A second sheet name, such as sheet_assistant.csv, scores a check not done by hand.
        name = sys.argv[2] if len(sys.argv) == 3 else "sheet.csv"
        made = json.loads((FOLDER / "made.json").read_text(encoding="utf-8"))
        result = score(read_sheet(FOLDER / name), made["sentences"])
        print(f"Scoring {name}.")
        counts = result["counts"]
        print(f"{result['total']} sentences from {result['summaries']} summaries. Simulated data.")
        print(f"Supported: {counts['supported']} ({result['supported']:.1%}). Target {TARGET:.0%}")
        print(f"Partly: {counts['partly']}. Not supported: {counts['not supported']}.")
        for dataset in ("46_network", "46_no_network"):
            print(f"  {dataset}: {dict(result.get(dataset, {}))}")
        print(f"Adds something beyond the evidence line: {result['adds_something']:.1%}")
        print("PASSED" if result["passed"] else "DID NOT PASS")
        for row in result["not_fully_supported"]:
            print(f"  {row['number']} [{row['evidence_id']}] {row['supported']}: {row['sentence']}")
    else:
        raise SystemExit("Give: make RUN RUN, or: score, or: score SHEET")


if __name__ == "__main__":
    main()
