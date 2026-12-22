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

from fraudai.db import connect_postgres
from fraudai.ingest.load import CLAIM_COLUMNS, LINK_COLUMNS, NUMBERS, load
from fraudai.ranking.split import ANSWER
from fraudai.ranking.summary import summary
from fraudai.reports.demo import RANKINGS, results, sample_packs, with_changed_amount
from fraudai.reports.render import PAGES, read_run
from fraudai.settings import ROOT

SAMPLE = ROOT / "data" / "sample"
OUTPUT = ROOT / "output" / "tour"
RUN = 104  # the saved run the tour follows; its packs are in data/sample/packs.json
CLAIM = "46_network/3120_12"  # the claim the tour follows (decision 54)
STEPS = {  # file name -> title, in the order a visitor reads them
    "index": "Start",
    "data": "Making the data",
    "loading": "Loading it",
    "ranking": "Ranking",
    "locking": "Locking the evidence",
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
    centre, radius = (360, 200), 150
    points = []
    for n, (label, is_confirmed) in enumerate(around):
        angle = math.radians(-80 + 160 * n / max(len(around) - 1, 1))
        x, y = centre[0] + radius * math.cos(angle), centre[1] + radius * math.sin(angle)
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
