"""Checks the real Kaggle files. Skipped where they are not present, such as on GitHub."""

import pytest

from fraudai.ingest.load import load
from fraudai.settings import ROOT

RAW = ROOT / "data" / "raw"
pytestmark = pytest.mark.skipif(
    not any(RAW.glob("*.csv")), reason="could not check: the Kaggle files are not here"
)


def test_row_counts_match_the_spec():
    data = load(RAW)
    assert data.rows_read == {"Beneficiary": 138_556, "Inpatient": 40_474, "Outpatient": 517_737}
    # Every row is either kept or listed. None may vanish.
    kept = len(data.patients) + len(data.claims)
    assert kept + len(data.rejected) == sum(data.rows_read.values())
    assert data.claims["Provider"].nunique() == 5_410
