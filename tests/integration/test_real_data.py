"""Checks the real Kaggle files. Skipped where they are not present, such as on GitHub."""

import pytest

from fraudai.ingest.load import load
from fraudai.ranking.baseline import find_size_groups
from fraudai.ranking.split import development_labels, save_split
from fraudai.settings import ROOT, load_settings

RAW = ROOT / "data" / "raw"
pytestmark = pytest.mark.skipif(
    not any(RAW.glob("*.csv")), reason="could not check: the Kaggle files are not here"
)


@pytest.fixture(scope="module")
def data():
    """Load the files once and share them, because loading takes several seconds."""
    return load(RAW)


def test_row_counts_match_the_spec(data):
    assert data.rows_read == {"Beneficiary": 138_556, "Inpatient": 40_474, "Outpatient": 517_737}
    # Every row is either kept or listed. None may vanish.
    kept = len(data.patients) + len(data.claims)
    assert kept + len(data.rejected) == sum(data.rows_read.values())
    assert data.claims["Provider"].nunique() == 5_410


def test_saved_split_is_the_one_the_settings_give(data):
    group = save_split()  # raises if the saved file differs
    assert group.value_counts().to_dict() == {"development": 4_328, "held_out": 1_082}
    assert set(group.index) == set(data.claims["Provider"])


def test_size_groups_in_settings_are_the_ones_the_rule_gives(data):
    labels = development_labels()
    counts = data.claims.groupby("Provider").size()[labels.index]
    assert tuple(find_size_groups(counts, labels)) == load_settings().size_group_limits
