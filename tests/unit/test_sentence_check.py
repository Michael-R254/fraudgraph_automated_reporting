import pytest

from fraudai.evidence.pack import lock
from fraudai.reports import sentence_check as sc
from fraudai.reports.llm import FAILED, UNREACHABLE, WRITTEN, Summary, plan
from tests.unit.test_render import facts


def pack(dataset, place):
    content = facts()
    content["ranking"][0]["value"] = place
    return lock(f"{dataset}/C{place}", content)


RUNS = [[pack("n", p) for p in range(1, 31)], [pack("x", p) for p in range(1, 31)]]


def test_the_choice_skips_the_top_20_takes_turns_and_repeats():
    order = sc.choose(RUNS, seed=42)
    assert all(sc.place(p) > sc.SKIP_TOP for p in order)
    assert [p.pack_id.split("/")[0] for p in order] == ["n", "x"] * 10
    assert order == sc.choose(RUNS, seed=42)
    assert order != sc.choose(RUNS, seed=7)


def written(content):
    """A summary that passed, with one line for each item code chose."""
    lines = tuple(f"Sentence about {i}. [{i}]" for i, _ in plan(content).values())
    return Summary(WRITTEN, lines, 1, "model", "prompt")


def test_it_stops_once_there_are_enough_and_skips_blocked_summaries(monkeypatch):
    monkeypatch.setattr(sc, "FEWEST_SUMMARIES", 3)
    monkeypatch.setattr(sc, "FEWEST_SENTENCES", 2)
    answers = iter([Summary(FAILED), *[None] * 10])

    def fake(content):
        return next(answers) or written(content)

    order = [pack("n", p) for p in range(21, 31)]
    records, rows = sc.make(order, {p.pack_id: 104 for p in order}, fake)
    assert [r["status"] for r in records] == [FAILED, WRITTEN, WRITTEN, WRITTEN]
    assert {r["claim"] for r in rows} == {"C22", "C23", "C24"}
    assert rows[0]["sentence"] == "Sentence about R1."  # the ID is shown in its own column
    assert rows[0]["evidence_id"] == "R1"
    assert "Car value is 9,999.00" in rows[0]["evidence_from_the_locked_pack"]
    assert [r["number"] for r in rows] == list(range(1, len(rows) + 1))
    assert all(r["supported"] == "" for r in rows)  # the reader judges, not the code


def test_too_few_or_no_llm_stops_it(monkeypatch):
    order = [pack("n", 21)]
    with pytest.raises(SystemExit, match="Only 1 summaries"):
        sc.make(order, {"n/C21": 104}, written)
    with pytest.raises(SystemExit, match="Ollama"):
        sc.make(order, {"n/C21": 104}, lambda content: Summary(UNREACHABLE))


MADE = [
    {"number": n, "dataset": d, "run": 104, "claim": f"C{n}", "sentence": f"S{n}"}
    for n, d in ((1, "46_network"), (2, "46_network"), (3, "46_no_network"))
]


def sheet(*answers):
    return [
        {
            **{k: str(v) for k, v in m.items()},
            "evidence_id": "R1",
            "supported": a,
            "adds_something": b,
        }
        for m, (a, b) in zip(MADE, answers, strict=True)
    ]


def test_the_score_counts_the_readers_answers():
    result = sc.score(sheet(("Supported", "no"), (" partly", "YES"), ("supported", "no")), MADE)
    assert (result["total"], result["summaries"]) == (3, 3)
    assert result["supported"] == pytest.approx(2 / 3)
    assert result["adds_something"] == pytest.approx(1 / 3)
    assert not result["passed"]
    assert [r["number"] for r in result["not_fully_supported"]] == ["2"]
    assert dict(result["46_no_network"]) == {"supported": 1}
    assert sc.score(sheet(*[("supported", "no")] * 3), MADE)["passed"]


def test_a_missing_answer_or_a_changed_sentence_is_refused():
    with pytest.raises(ValueError, match="rows without a valid answer: 2, 3"):
        sc.score(sheet(("supported", "no"), ("", "no"), ("maybe", "no")), MADE)
    changed = sheet(*[("supported", "no")] * 3)
    changed[1]["sentence"] = "Edited in Excel"
    with pytest.raises(ValueError, match="not the ones that were made"):
        sc.score(changed, MADE)


def test_a_sheet_saved_by_excel_in_either_encoding_can_be_read(tmp_path):
    for encoding in ("utf-8-sig", "cp1252"):
        path = tmp_path / f"{encoding}.csv"
        path.write_text("number,sentence\n1,Café claim\n", encoding=encoding)
        assert sc.read_sheet(path) == [{"number": "1", "sentence": "Café claim"}]
