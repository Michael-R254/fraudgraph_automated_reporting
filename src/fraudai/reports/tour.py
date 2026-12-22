"""The guided tour for recruiters (decision 54). It only shows the system and adds no fraud logic.

Make its two sample files again (Postgres must be running, and the local data must be there):
    uv run python -m fraudai.reports.tour
"""

import json
from pathlib import Path

from fraudai.db import connect_postgres
from fraudai.ranking.summary import summary
from fraudai.reports.render import read_run
from fraudai.settings import ROOT

SAMPLE = ROOT / "data" / "sample"
RUN = 104  # the saved run the tour follows; its packs are in data/sample/packs.json


def make_samples(folder: Path = SAMPLE) -> list[Path]:
    with connect_postgres() as connection:
        run = read_run(connection, RUN)
    files = {"summary.json": summary(), f"run_{RUN}.json": run}
    for name, content in files.items():
        (folder / name).write_text(json.dumps(content, indent=1) + "\n", encoding="utf-8")
    return [folder / name for name in files]


if __name__ == "__main__":
    for path in make_samples():
        print(f"Saved {path.relative_to(ROOT)}")
