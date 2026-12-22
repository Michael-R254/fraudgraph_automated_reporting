"""A short demo from saved results. It needs no databases, passwords or LLM.

It does not work out the ranking again. The README has the full steps for that.

Run it:  uv run python -m fraudai.reports.demo
"""

import json
import os
import webbrowser
from dataclasses import replace
from pathlib import Path

import pandas as pd

from fraudai.evidence.pack import LockedPack
from fraudai.reports.render import save
from fraudai.settings import ROOT
from fraudai.signals import FLAGGED

SAMPLE = ROOT / "data" / "sample"
OUTPUT = ROOT / "output" / "demo"
TOUR = ROOT / "output" / "tour"
RANKINGS = {
    "1 amount": "Claim amount only",
    "2 details": "Claim details",
    "3 details + S2": "Adding connections",
    "4 details + S2 + S1": "Adding confirmed cases too",
}


def sample_packs(folder: Path = SAMPLE) -> list[LockedPack]:
    return [LockedPack(**p) for p in json.loads((folder / "packs.json").read_text("utf-8"))]


def results(folder: Path = SAMPLE) -> pd.DataFrame:
    """Share of the fraud found in the top 10% of claims, for both datasets together."""
    table = pd.read_csv(folder / "comparison.csv")
    table = table[table["measure"] == "found in top 10%"]
    table = table.pivot(index="ranking", columns="dataset", values="average")
    return table.loc[list(RANKINGS)].rename(index=RANKINGS)


def with_changed_amount(pack: LockedPack) -> LockedPack:
    """A copy with 1 added to the claim amount, and nothing else touched."""
    amount = pack.read()["claim"][1]["value"]
    old, new = (f'"name": "Claim amount", "value": {json.dumps(n)}' for n in (amount, amount + 1))
    if old not in pack.content:
        raise ValueError(f"{pack.pack_id} has no claim amount to change")
    return replace(pack, content=pack.content.replace(old, new))


def main(sample: Path = SAMPLE, output: Path = OUTPUT, tour: Path = TOUR) -> None:
    print("FraudAI demo. All data is simulated. A person decides about every claim.")
    print("It shows saved results and does not work out the ranking again.\n")

    print("1. Do connections between claims help?")
    print("   Share of the fraud found by checking the top 10% of claims. By chance: 10%.")
    print(f"   {'Ranking':<28}{'Effect planted':>16}{'No effect':>12}")
    for name, row in results(sample).iterrows():
        print(f"   {name:<28}{row['network']:>16.0%}{row['no_network']:>12.0%}")
    print("   Connections helped only where the effect was planted. This shows the method works,")
    print("   not that it catches real fraud.\n")

    packs = sample_packs(sample)
    for pack in packs:
        pack.read()  # stops with an error if the pack was changed
    print(f"2. Is the evidence unchanged? All {len(packs)} packs match their fingerprints.")
    try:
        with_changed_amount(packs[0]).read()
    except ValueError as problem:
        print(f"   With 1 added to a claim amount, a copy was refused: {problem}.\n")
    else:
        raise SystemExit("A changed pack was accepted. The lock is not working.")

    print("3. Reports for an investigator. Open them in a browser:")
    for pack in packs:
        facts = pack.read()
        flagged = [s["id"] for s in facts["signals"] if s["status"] == FLAGGED]
        signals = f"flagged: {', '.join(flagged)}" if flagged else "no signal flagged"
        print(f"   {pack.pack_id}, number {facts['ranking'][0]['value']} on its list, {signals}")
        print(f"      {save(pack, output)}")

    from fraudai.reports.tour import build  # here, because the tour borrows from this file

    page = build(tour, sample)
    print("\n4. A guided tour that follows one claim from the data to a person's decision:")
    print(f"   {page}")
    # GitHub's computer sets CI and has no browser. Everywhere else, open the tour.
    if not os.environ.get("CI"):
        webbrowser.open(page.as_uri())


if __name__ == "__main__":
    main()
