"""The reader test, task 8.4 (decision 51). Code picks the cases and makes the pages; a person
asks the readers and types in their answers.

1. Make the pages and the two answer sheets (Ollama and Postgres must be running):
       uv run python -m fraudai.reports.reader_test make 104 105
2. Sit with each reader. Type their answers into answers.csv and end.csv in Excel, and save them
   as CSV in the same place. Leave a reader's rows empty if that reader was not asked.
3. Count the answers:
       uv run python -m fraudai.reports.reader_test score
"""

import csv
import json
import random
import sys
from collections import Counter
from statistics import median

from fraudai.audit.store import read_pack
from fraudai.db import connect_postgres
from fraudai.evidence.pack import LockedPack
from fraudai.reports.llm import UNREACHABLE, summarise
from fraudai.reports.render import GENERIC, report
from fraudai.reports.sentence_check import read_sheet
from fraudai.settings import ROOT, load_settings
from fraudai.signals import FLAGGED

FOLDER = ROOT / "output" / "reader_test"
NETWORK, NO_NETWORK = "46_network", "46_no_network"
CASE_A = f"{NETWORK}/3120_12"  # chosen by hand: its innocent explanation does not fit
OTHER_CASES = {"B": (NETWORK, False), "C": (NO_NETWORK, True), "D": (NO_NETWORK, False)}
READERS = [f"R{n}" for n in range(1, 9)]
TAILORED = "tailored"
DECISIONS = ("investigator", "no action", "more information")
YES_NO = ("yes", "no", "unsure")
GIVEN = ["reader", "case", "dataset", "claim", "version", "page", "accepted_reasons"]
ANSWERS = ["decision", "confidence", "why_on_list", "why_correct", "check_first"]
END_GIVEN = ["reader"]
END = [
    "helped_more", "why", "suggested_check_helped", "odd_reason", "explanations_fit",
    "summary_added",
]  # fmt: skip
COVER = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Reader test</title>
<style>body { font: 16px/1.5 system-ui, sans-serif; max-width: 46rem; margin: 2rem auto; }</style>
</head><body>
<h1>Thank you for helping</h1>
<p><strong>All data is simulated.</strong> The claims are made up by a computer program. No real
people, cars or garages are involved.</p>
<p>You will see four claims that a computer picked for a person to review. Two pages are laid out
one way and two another way. The system only flags claims. A person always decides.</p>
<p>Your name is not recorded. You may stop at any time.</p>
<h2>For each claim</h2>
<ol>
<li>What would you do: pass it to an investigator, take no further action, or request more
information?</li>
<li>How sure are you, from 1 (not at all) to 5 (very)?</li>
<li>In your own words, why is this claim on the list?</li>
<li>What would you check first?</li>
</ol>
<h2>At the end</h2>
<ol>
<li>Which layout helped you more, and why?</li>
<li>On claims with no signal flagged, did the suggested check help?</li>
<li>Did any reason read oddly to you?</li>
<li>Did the possible innocent explanations fit the claims?</li>
<li>Did the summary at the top add anything?</li>
</ol>
</body></html>
"""


def flagged(locked: LockedPack) -> bool:
    return any(signal["status"] == FLAGGED for signal in locked.read()["signals"])


def choose(packs: list[LockedPack], seed: int) -> dict[str, LockedPack]:
    """Case A by hand, then one random pack for each other case's dataset and flag."""
    chosen = {"A": next(p for p in packs if p.pack_id == CASE_A)}
    for case, (dataset, signal) in OTHER_CASES.items():
        pool = sorted(
            (
                p
                for p in packs
                if p.pack_id.startswith(f"{dataset}/")
                and flagged(p) == signal
                and p.pack_id != CASE_A
            ),
            key=lambda p: p.pack_id,
        )
        chosen[case] = random.Random(seed).choice(pool)
    return chosen


def version(reader: str, case: str) -> str:
    """Odd readers see A and B tailored, even readers C and D, so each case is seen both ways."""
    odd = int(reader[1:]) % 2 == 1
    return TAILORED if odd == (case in "AB") else GENERIC


def accepted(pack: dict) -> str:
    """Answers to "why is it on the list" that count as correct: a flagged signal, or one of the
    top three reasons that raised the score."""
    signals = [f"{s['id']} {s['name']}" for s in pack["signals"] if s["status"] == FLAGGED]
    raised = sorted((r for r in pack["reasons"] if r["push"] > 0), key=lambda r: -r["push"])
    return "; ".join(signals + [f"{r['id']} {r['name']}" for r in raised[:3]])


def make(chosen: dict[str, LockedPack], run_of: dict[str, int], summarise=summarise) -> dict:
    """Both pages for each case, with one frozen summary each. Gives what was made."""
    FOLDER.mkdir(parents=True, exist_ok=True)
    cases = {}
    for case, locked in chosen.items():
        pack = locked.read()
        summary = summarise(pack)
        if summary.status == UNREACHABLE:
            raise SystemExit("Ollama is not answering, or the model is not downloaded")
        for kind, name in (("investigator", TAILORED), (GENERIC, GENERIC)):
            page = report(kind, locked, summary=summary)
            (FOLDER / f"case_{case}_{name}.html").write_text(page, encoding="utf-8")
        cases[case] = {
            "pack": locked.pack_id,
            "run": run_of[locked.pack_id],
            "accepted": accepted(pack),
            "summary": summary._asdict(),
        }
    (FOLDER / "cover.html").write_text(COVER, encoding="utf-8")
    answers = [
        {
            "reader": reader,
            "case": case,
            "dataset": made["pack"].split("/")[0],
            "claim": made["pack"].split("/")[1],
            "version": version(reader, case),
            "page": f"case_{case}_{version(reader, case)}.html",
            "accepted_reasons": made["accepted"],
        }
        for reader in READERS
        for case, made in cases.items()
    ]
    return {"cases": cases, "answers": answers, "end": [{"reader": r} for r in READERS]}


def _status(rows: list[dict], columns: list[str]) -> str:
    filled = [bool(row[column].strip()) for row in rows for column in columns]
    return "not asked" if not any(filled) else "finished" if all(filled) else "did not finish"


def score(answers: list[dict], end: list[dict], made: dict) -> dict:
    """Count the answers. Refuses a changed given column or an answer that is not allowed."""
    if [{c: row[c] for c in GIVEN} for row in answers] != made["answers"]:
        raise ValueError("answers.csv does not match the cases and pages that were made")
    if [{c: row[c] for c in END_GIVEN} for row in end] != made["end"]:
        raise ValueError("end.csv does not match the readers that were made")
    status, problems = {}, []
    for reader in READERS:
        mine = [row for row in answers if row["reader"] == reader]
        last = [row for row in end if row["reader"] == reader]
        found = {_status(mine, ANSWERS), _status(last, END)}
        status[reader] = found.pop() if len(found) == 1 else "did not finish"
        if status[reader] != "finished":
            continue
        for row in mine:
            row.update({c: row[c].strip().lower() for c in ("decision", "why_correct")})
            if (
                row["decision"] not in DECISIONS
                or row["confidence"].strip() not in list("12345")
                or row["why_correct"] not in ("yes", "no")
            ):
                problems.append(f"{reader} case {row['case']}")
        for row in last:
            row.update({c: row[c].strip().lower() for c in END if c != "why"})
            if row["helped_more"] not in (TAILORED, GENERIC, "same") or any(
                row[c] not in YES_NO for c in END[2:]
            ):
                problems.append(f"{reader} end")
    if problems:
        raise ValueError(f"answers that are not allowed: {', '.join(problems)}")
    done = [row for row in answers if status[row["reader"]] == "finished"]
    finished_end = [row for row in end if status[row["reader"]] == "finished"]

    def summary(rows: list[dict]) -> dict:
        return {
            "answers": len(rows),
            "why_correct": sum(row["why_correct"] == "yes" for row in rows),
            "median_confidence": median(int(row["confidence"]) for row in rows) if rows else None,
            "decisions": Counter(row["decision"] for row in rows),
        }

    return {
        "status": Counter(status.values()),
        "by_version": {
            v: summary([r for r in done if r["version"] == v]) for v in (TAILORED, GENERIC)
        },
        "by_version_and_dataset": {
            (v, d): summary([r for r in done if r["version"] == v and r["dataset"] == d])
            for v in (TAILORED, GENERIC)
            for d in (NETWORK, NO_NETWORK)
        },
        "by_case": {
            (c, v): summary([r for r in done if r["case"] == c and r["version"] == v])
            for c in "ABCD"
            for v in (TAILORED, GENERIC)
        },
        "helped_more": Counter(row["helped_more"] for row in finished_end),
        "end": {c: Counter(row[c] for row in finished_end) for c in END[2:]},
    }


def _write(name: str, rows: list[dict], columns: list[str]) -> None:
    # "x" refuses to replace a sheet that may already hold answers.
    with (FOLDER / name).open("x", encoding="utf-8-sig", newline="") as sheet:
        writer = csv.DictWriter(sheet, columns, restval="")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    if sys.argv[1:2] == ["make"] and len(sys.argv) == 4:
        if (FOLDER / "answers.csv").exists() or (FOLDER / "end.csv").exists():
            raise SystemExit(
                "The answer sheets exist already. They may hold answers, so they are kept"
            )
        with connect_postgres() as connection:
            connection.read_only = True
            packs, run_of = [], {}
            for run_id in (int(run) for run in sys.argv[2:]):
                ids = connection.execute(
                    "SELECT pack_id FROM run_packs WHERE run_id = %s", (run_id,)
                ).fetchall()
                packs += [read_pack(connection, run_id, pack_id) for (pack_id,) in ids]
                run_of |= {pack_id: run_id for (pack_id,) in ids}
        made = make(choose(packs, load_settings().random_seed), run_of)
        _write("answers.csv", made["answers"], GIVEN + ANSWERS + ["note"])
        _write("end.csv", made["end"], END_GIVEN + END + ["note"])
        (FOLDER / "made.json").write_text(json.dumps(made, indent=1), encoding="utf-8")
        print("The data is simulated. Cases, and their summaries:")
        for case, found in made["cases"].items():
            print(f"  {case}: {found['pack']} (run {found['run']}), {found['summary']['status']}")
        print(f"Pages and sheets are in {FOLDER.relative_to(ROOT)}. Start with cover.html.")
    elif sys.argv[1:] == ["score"]:
        made = json.loads((FOLDER / "made.json").read_text(encoding="utf-8"))
        result = score(read_sheet(FOLDER / "answers.csv"), read_sheet(FOLDER / "end.csv"), made)
        print(f"Readers: {dict(result['status'])}. The data is simulated.")
        print("Tailored and generic, side by side:")
        for name, part in (
            ("version", result["by_version"]),
            ("version and dataset", result["by_version_and_dataset"]),
            ("case and version", result["by_case"]),
        ):
            print(f" By {name}:")
            for key, found in part.items():
                print(
                    f"  {key}: {found['answers']} answers, why correct {found['why_correct']}, "
                    f"median confidence {found['median_confidence']}, "
                    f"decisions {dict(found['decisions'])}"
                )
        print(f"Which helped more: {dict(result['helped_more'])}")
        for question, counts in result["end"].items():
            print(f"  {question}: {dict(counts)}")
    else:
        raise SystemExit("Give: make RUN RUN, or: score")


if __name__ == "__main__":
    main()
