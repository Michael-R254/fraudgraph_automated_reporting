"""The guided tour for recruiters (decision 54). It only shows the system and adds no fraud logic.

Build it (no databases, passwords or LLM needed):
    uv run python -m fraudai.reports.tour

Make its two sample files again (Postgres must be running, and the local data must be there):
    uv run python -m fraudai.reports.tour samples
"""

import csv
import json
import math
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from fraudai.db import connect_postgres
from fraudai.ingest.load import CLAIM_COLUMNS, LINK_COLUMNS, NUMBERS, load
from fraudai.ranking.split import ANSWER
from fraudai.ranking.summary import summary
from fraudai.reports.demo import RANKINGS, results, sample_packs, with_changed_amount
from fraudai.reports.render import PAGES, read_run, report
from fraudai.settings import ROOT

SAMPLE = ROOT / "data" / "sample"
OUTPUT = ROOT / "output" / "tour"
RUN = 104  # the saved run the tour follows; its packs are in data/sample/packs.json
REPOSITORY = "https://github.com/Michael-R254/fraudgraph_automated_workflow"
CLAIM = "46_network/3120_12"  # the claim the tour follows (decision 54)
STEPS = {  # file name -> title, in the order a visitor reads them
    "index": "Start",
    "data": "Making the data",
    "loading": "Loading it",
    "ranking": "Ranking",
    "locking": "Locking the evidence",
    "case": "The case",
    "review": "The review",
    "outcomes": "The outcomes",
    "results": "What it showed",
}
# The replayed decisions (decision 54): made up for the tour, labelled, and never saved anywhere.
REVIEWER, NOTE = "DEMO", "Demo replay, not saved"
OUTCOMES = {  # part of the outcomes page -> title, the choices replayed in order, what happens next
    "confirm": (
        "Confirm",
        ["confirm"],
        "The claim is passed to an investigator, who looks into it further, with the investigator report.",
    ),
    "dismiss": (
        "Dismiss",
        ["dismiss"],
        "No further action. The claim carries on through the normal process. The system never turns a claim down: it can only put a claim in front of a person, and the person decided it needs nothing more.",
    ),
    "more": (
        "Request more information",
        ["request more information"],
        "The claim waits until the missing details arrive, then a person looks again.",
    ),
    "change": (
        "A change of mind",
        ["request more information", "confirm"],
        "The reviewer first asked for more information, then confirmed once it arrived. The newest row is the current decision. The earlier row is kept, because a decision is never changed or deleted.",
    ),
}


def make_samples(folder: Path = SAMPLE) -> list[Path]:
    with connect_postgres() as connection:
        run = read_run(connection, RUN)
    files = {"summary.json": summary(), f"run_{RUN}.json": run}
    for name, content in files.items():
        (folder / name).write_text(json.dumps(content, indent=1) + "\n", encoding="utf-8")
    return [folder / name for name in files]


def made_up_files(folder: Path, extra_column: str | None = None) -> None:
    """One made-up claim with made-up names, in the same layout as the simulator's files."""
    claim = {c: "1" for c in NUMBERS} | {
        "ClaimID": "D1_11",
        "IDPH": "D1",
        "ContractID": "D1_1",
        "Coverage": "TPL",
        "Fuel": "Diesel",
        "Police": "No",
        "Broker": "",
        "Expert": "",
        "Garage": "Fixwell Motors",
        "Policyholder": "Doe, Alex",
    }
    if extra_column:
        claim[extra_column] = "TRUE"
    links = [
        ("D1_11", "Policyholder", "Doe, Alex"),
        ("D1_11", "Person", "Example, Sam"),
        ("D1_11", "Garage", "Fixwell Motors"),
    ]
    with (folder / "madeup_claims.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, [*CLAIM_COLUMNS, *([extra_column] if extra_column else [])])
        writer.writeheader()
        writer.writerow(claim)
    with (folder / "madeup_links.csv").open("w", newline="", encoding="utf-8") as file:
        csv.writer(file).writerows([LINK_COLUMNS, *links])


def loading_live() -> dict:
    """Runs the real loader on made-up files: one with an answer column, one with names."""
    with tempfile.TemporaryDirectory() as folder:
        made_up_files(Path(folder), extra_column=ANSWER)
        try:
            load("madeup", Path(folder))
        except ValueError as problem:
            refused = str(problem)
        else:
            raise SystemExit("A file with an answer column was accepted. The guard is broken.")
        made_up_files(Path(folder))
        before = list(csv.reader((Path(folder) / "madeup_links.csv").open(encoding="utf-8")))
        after = load("madeup", Path(folder)).links[LINK_COLUMNS].values.tolist()
    return {"refused": refused, "names": list(zip(before[1:], after, strict=True))}


def drawing(pack: dict) -> dict:
    """Where to draw claim 3120_12 and its links. Every label comes from the locked pack."""
    signals = {s["id"]: s for s in pack["signals"]}
    garage = pack["claim"][7]["value"]
    confirmed = [
        case["claim"]
        for case in signals["S1"]["evidence"]["confirmed"]
        if any(party["id"] == garage for party in case["through"])
    ]
    others = signals["S2"]["evidence"]["through_garage"] - len(confirmed)
    around = [(name, True) for name in confirmed] + ([(f"{others} more", False)] if others else [])
    centre, radius, top = (360, 200), 175, 46
    points = []
    for n, (label, is_confirmed) in enumerate(around):
        # Even steps down the page, not around the curve, so no circle covers the label above it.
        y = top + 2 * (centre[1] - top) * n / max(len(around) - 1, 1)
        x = centre[0] + math.sqrt(radius**2 - (y - centre[1]) ** 2)
        points.append({"x": round(x), "y": round(y), "label": label, "confirmed": is_confirmed})
    earlier = [e["claim"] for e in signals["S3"]["evidence"]["earlier"]]
    return {
        "claim": pack["claim"][0]["value"],
        "garage": garage,
        "garage_at": centre,
        "around": points,
        "others": others,
        "confirmed": len(confirmed),
        "earlier": earlier,
    }


def replay(choices: list[str], made: str) -> list[dict]:
    """Decision rows for the tour only. They are never written to any database."""
    return [
        {
            "label": f"Replay {n}",
            "decision": choice,
            "reviewer": REVIEWER,
            "note": NOTE,
            "made": made,
        }
        for n, choice in enumerate(choices, start=1)
    ]


def gain(table: pd.DataFrame, dataset: str) -> float:
    """The rise in PR-AUC from ranking 2 (claim details) to ranking 4 (adding connections)."""
    pr_auc = table[(table["dataset"] == dataset) & (table["measure"] == "PR-AUC")]
    average = pr_auc.set_index("ranking")["average"]
    return average["4 details + S2 + S1"] - average["2 details"]


def build(output: Path = OUTPUT, sample: Path = SAMPLE) -> Path:
    """Writes every page of the tour to one folder, with links that still work when zipped."""
    built = datetime.now(UTC).strftime("%d %B %Y, %H:%M UTC")
    packs = sample_packs(sample)
    for pack in packs:
        pack.read()  # stops with an error if a saved pack was changed
    locked = next(p for p in packs if p.pack_id == CLAIM)
    try:
        with_changed_amount(locked).read()
    except ValueError as problem:
        changed = str(problem)
    else:
        raise SystemExit("A changed pack was accepted. The lock is not working.")
    totals = json.loads((sample / "summary.json").read_text("utf-8"))
    pack = locked.read()
    shared = {
        "steps": STEPS,
        "built": built,
        "pack": pack,
        "ranking": {fact["id"]: fact["value"] for fact in pack["ranking"]},
        "totals": totals,
        "development": results(sample).to_dict("index"),
        "final": {
            name: {
                kind: totals["final_test"][kind]["found in top 10%"][key]
                for kind in totals["final_test"]
            }
            for key, name in RANKINGS.items()
        },
        "live": loading_live(),
        "drawing": drawing(pack),
        "packs": [p.pack_id for p in packs],
        "changed": changed,
    }
    output.mkdir(parents=True, exist_ok=True)
    # The real reports, made by the same code as always. No summary: that needs a local LLM.
    for kind in ("investigator", "handler"):
        (output / f"report_{kind}.html").write_text(report(kind, locked), encoding="utf-8")
    run = json.loads((sample / f"run_{RUN}.json").read_text("utf-8"))
    for part, (_, choices, _) in OUTCOMES.items():
        rows = replay(choices, built)
        page = report("auditor", locked, run=run, decisions=rows)
        (output / f"report_auditor_{part}.html").write_text(page, encoding="utf-8")
        shared.setdefault("replayed", {})[part] = rows
    comparison = pd.read_csv(sample / "comparison.csv")
    shared |= {
        "run": run,
        "outcomes": OUTCOMES,
        "development_gain": {k: gain(comparison, k) for k in ("network", "no_network")},
        "repository": REPOSITORY,
        "reviewer": REVIEWER,
        "note": NOTE,
    }
    names = list(STEPS)
    for n, name in enumerate(names):
        page = PAGES.get_template(f"tour/{name}.html").render(
            shared,
            name=name,
            title=STEPS[name],
            number=n + 1,
            back=names[n - 1] if n else None,
            next=names[n + 1] if n + 1 < len(names) else None,
        )
        (output / f"{name}.html").write_text(page, encoding="utf-8")
    return output / "index.html"


if __name__ == "__main__":
    if sys.argv[1:] == ["samples"]:
        for path in make_samples():
            print(f"Saved {path.relative_to(ROOT)}")
    elif sys.argv[1:]:
        raise SystemExit("Give no argument to build the tour, or 'samples' to remake its files")
    else:
        print(f"Tour built. Open {build()}")
