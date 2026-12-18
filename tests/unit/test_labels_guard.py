"""Fraud answers may be used only by training and evaluation code in fraudai/ranking/."""

import re

from fraudai.settings import ROOT

ANSWERS = re.compile(
    r"\b(Fraud|Criminal|ExpertJudgement|fraudScore|n[12]\.\w+|n[12]Size)\b|_answers|data/labels"
)


def files_using_answers(source):
    return [
        path.relative_to(source).as_posix()
        for path in source.rglob("*.py")
        if path.relative_to(source).parts[0] != "ranking"
        and ANSWERS.search(path.read_text(encoding="utf-8"))
    ]


def test_only_ranking_code_uses_the_answers():
    assert files_using_answers(ROOT / "src" / "fraudai") == []


def test_the_guard_notices_a_leak(tmp_path):
    for folder in ("signals", "ranking"):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "x.py").write_text('claims["Fraud"]', encoding="utf-8")
    assert files_using_answers(tmp_path) == ["signals/x.py"]


def test_no_cypher_uses_the_answers():
    for path in (ROOT / "cypher").rglob("*.cypher"):
        assert not ANSWERS.search(path.read_text(encoding="utf-8"))
