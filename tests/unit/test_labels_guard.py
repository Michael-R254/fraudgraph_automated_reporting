"""Fraud answers may be used only by training and evaluation code in fraudai/ranking/."""

import re

import pytest

from fraudai.ingest.load import CLAIM_COLUMNS, LEFT_OUT, LINK_COLUMNS, load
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


def write_headers(folder, claims, links):
    (folder / "x_claims.csv").write_text(",".join(claims) + "\n", encoding="utf-8")
    (folder / "x_links.csv").write_text(",".join(links) + "\n", encoding="utf-8")


@pytest.mark.parametrize("in_claims", [True, False])
@pytest.mark.parametrize(
    "answer",
    [
        *("Fraud", "Criminal", "ExpertJudgement", "fraudScore"),
        *("n1Size", "n2Size", "n1.ratioFraud", "n2.ratioFraud"),
        *("fraud", " Fraud", "is_fraud"),  # lightly disguised
    ],
)
def test_a_file_with_an_answer_column_is_refused(tmp_path, answer, in_claims):
    extra_claim, extra_link = ([answer], []) if in_claims else ([], [answer])
    write_headers(tmp_path, CLAIM_COLUMNS + extra_claim, LINK_COLUMNS + extra_link)
    with pytest.raises(ValueError, match="could hold the answers"):
        load("x", tmp_path)


def test_no_answer_is_on_the_list_of_known_columns():
    assert not [c for c in [*CLAIM_COLUMNS, *LEFT_OUT, *LINK_COLUMNS] if ANSWERS.search(c)]


@pytest.mark.parametrize(
    ("columns", "message"),
    [(CLAIM_COLUMNS[1:], "Missing columns"), ([*CLAIM_COLUMNS, "Garage"], "same name")],
)
def test_missing_and_repeated_columns_are_refused(tmp_path, columns, message):
    write_headers(tmp_path, columns, LINK_COLUMNS)
    with pytest.raises(ValueError, match=message):
        load("x", tmp_path)
