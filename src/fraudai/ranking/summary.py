"""Totals for the guided tour (decision 54). It is here because only ranking code may open the
fraud answers. It gives counts and averages only, never a single claim's answer.
"""

from pathlib import Path

import pandas as pd

from fraudai.ingest.load import load
from fraudai.ranking.split import read_answers
from fraudai.settings import ROOT, load_settings

FINAL = ROOT / "data" / "processed" / "final_test.csv"


def counts(dataset: str) -> dict:
    """Totals for one development dataset, such as "46_network"."""
    data = load(dataset)
    seed, kind = dataset.split("_", 1)
    fraud = read_answers(int(seed), kind, data.claims["ClaimID"], load_settings())
    return {
        "claims": len(data.claims),
        "links": data.links["party_type"].value_counts().sort_index().to_dict(),
        "rows_refused": len(data.rejected),
        "fraud_claims": int(fraud.sum()),
    }


def final_averages(path: Path = FINAL) -> dict:
    """Only the final test's averages that the README already shows."""
    table = pd.read_csv(path, comment="#", nrows=24)
    table = table.pivot_table(index=["dataset", "ranking"], columns="measure", values="average")
    found = table["found in top 10%"].unstack("ranking").round(4)
    gain = table["PR-AUC"].unstack("ranking")
    gain = (gain["4 details + S2 + S1"] - gain["2 details"]).round(4)
    return {
        dataset: {"found in top 10%": found.loc[dataset].to_dict(), "PR-AUC gain": gain[dataset]}
        for dataset in found.index
    }


def summary() -> dict:
    seed = load_settings().development_seed
    return {
        "note": "Simulated data. Totals only, made by fraudai.ranking.summary.",
        "datasets": {f"{seed}_{k}": counts(f"{seed}_{k}") for k in ("network", "no_network")},
        "final_test": final_averages(),
    }
