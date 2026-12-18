"""Fraud labels may be used only by the split and evaluation code in fraudai/ranking/."""

import re

from fraudai.settings import ROOT

LABELS = re.compile(r"PotentialFraud|\blabels?\b", re.IGNORECASE)


def files_mentioning_labels(source):
    return [
        path.relative_to(source).as_posix()
        for path in source.rglob("*.py")
        if path.relative_to(source).parts[0] != "ranking"
        and LABELS.search(path.read_text(encoding="utf-8"))
    ]


def test_only_ranking_code_mentions_the_labels():
    assert files_mentioning_labels(ROOT / "src" / "fraudai") == []


def test_the_guard_notices_a_leak(tmp_path):
    for folder in ("signals", "ranking"):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "x.py").write_text('read("data/labels/x.csv")', encoding="utf-8")
    assert files_mentioning_labels(tmp_path) == ["signals/x.py"]


def test_no_cypher_mentions_the_fraud_column():
    for path in (ROOT / "cypher").rglob("*.cypher"):
        assert "PotentialFraud" not in path.read_text(encoding="utf-8")
