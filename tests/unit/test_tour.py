"""The tour's sample files are in Git, so they must hold totals only (decision 54)."""

import html
import json
import re

import neo4j
import psycopg

from fraudai.reports.tour import (
    NOTE,
    OUTCOMES,
    REPOSITORY,
    REVIEWER,
    RUN,
    SAMPLE,
    STEPS,
    build,
)

ANSWER_COLUMNS = {"Fraud", "Criminal", "ExpertJudgement", "fraudScore"}


def everything(value) -> list[str]:
    """Every key and every text value in a JSON file, however deep."""
    if isinstance(value, dict):
        return [str(k) for k in value] + [s for v in value.values() for s in everything(v)]
    if isinstance(value, list):
        return [s for v in value for s in everything(v)]
    return [value] if isinstance(value, str) else []


def test_no_claim_or_answer_is_in_the_tour_samples():
    for name in ("summary.json", f"run_{RUN}.json"):
        words = everything(json.loads((SAMPLE / name).read_text("utf-8")))
        assert not [w for w in words if re.search(r"\d+_\d{2}\b", w)], f"a claim ID in {name}"
        assert not [w for w in words if w in ANSWER_COLUMNS or re.match(r"n[12]\W", w)], name


def test_the_summary_holds_only_development_totals_and_published_final_averages():
    summary = json.loads((SAMPLE / "summary.json").read_text("utf-8"))
    assert set(summary["datasets"]) == {"46_network", "46_no_network"}
    for totals in summary["datasets"].values():
        assert set(totals) == {"claims", "links", "rows_refused", "fraud_claims"}
        assert totals["fraud_claims"] < totals["claims"]
    for final in summary["final_test"].values():
        assert set(final) == {"found in top 10%", "PR-AUC gain"}  # both are in the README


def test_the_run_record_has_no_data_rows():
    run = json.loads((SAMPLE / f"run_{RUN}.json").read_text("utf-8"))
    assert run["run_id"] == RUN and not run["unsaved_code"]
    assert set(run) == {
        *("run_id", "dataset", "data_fingerprint", "answers_fingerprint", "settings"),
        *("code_version", "unsaved_code", "saved"),
    }


def test_the_tour_builds_without_databases_and_every_page_keeps_the_rules(tmp_path, monkeypatch):
    def refuse(*arguments, **options):
        raise AssertionError("the tour must not need a database")

    monkeypatch.setattr(psycopg, "connect", refuse)
    monkeypatch.setattr(neo4j.GraphDatabase, "driver", refuse)
    build(tmp_path)
    pages = {path.name: path.read_text("utf-8") for path in tmp_path.glob("*.html")}
    assert {f"{name}.html" for name in STEPS} <= set(pages)
    for name in STEPS:
        assert "Page built on" in pages[f"{name}.html"], name
    for name, page in pages.items():  # the tour pages and the reports they link to
        assert "simulated" in page, name
        assert not re.search(r"fraudulent|guilty|reject", page, re.IGNORECASE), name
        for link in re.findall(r'href="([^"]+)"', page):
            if link.startswith("https://"):
                continue  # a web page, such as the repository, not part of the tour
            file, _, part = link.partition("#")
            assert (tmp_path / file).is_file(), f"{name} links to {link}, which does not exist"
            assert not part or f'id="{part}"' in pages[file], f"{name} links to {link}"


def test_the_live_steps_really_run(tmp_path):
    build(tmp_path)
    loading = html.unescape((tmp_path / "loading.html").read_text("utf-8"))
    assert "Unknown columns could hold the answers: ['Fraud']" in loading
    assert "<td>Example, Sam</td><td>Person 0001</td>" in loading
    assert "<td>Fixwell Motors</td><td>Garage N01</td>" in loading
    locking = (tmp_path / "locking.html").read_text("utf-8")
    assert "46_network/3120_12 version 1 was changed after locking" in locking


def test_every_replayed_decision_is_labelled_and_nothing_is_saved(tmp_path, monkeypatch):
    def refuse(*arguments, **options):
        raise AssertionError("a replayed decision must never reach a database")

    monkeypatch.setattr(psycopg, "connect", refuse)
    build(tmp_path)
    rows = 0
    for path in [tmp_path / "outcomes.html", *tmp_path.glob("report_auditor_*.html")]:
        for row in re.findall(r"<tr><td>Replay \d.*?</tr>", path.read_text("utf-8")):
            assert f"<td>{REVIEWER}</td><td>{NOTE}</td>" in row, path.name
            rows += 1
    replayed = sum(len(choices) for _, choices, _ in OUTCOMES.values())
    assert rows == 2 * replayed  # once on the outcomes page, once in its auditor report
    assert {"confirm", "dismiss", "request more information"} <= {
        choice for _, choices, _ in OUTCOMES.values() for choice in choices
    }


def test_the_last_page_says_how_to_run_it(tmp_path):
    build(tmp_path)
    page = (tmp_path / "results.html").read_text("utf-8")
    for command in (f"git clone {REPOSITORY}.git", "uv run python -m fraudai.reports.demo"):
        assert command in page


def test_no_label_in_the_drawing_is_covered_by_a_circle_or_a_line(tmp_path):
    build(tmp_path)
    svg = (tmp_path / "loading.html").read_text("utf-8").split("<svg")[1].split("</svg>")[0]
    shapes = [
        (tag, dict(re.findall(r'([\w-]+)="([^"]*)"', attributes)), text)
        for tag, attributes, text in re.findall(r"<(line|circle|text) ([^>]*)>([^<]*)", svg)
    ]
    dots = []  # x, y and radius: circles as they are, lines as 101 small dots
    for tag, a, _ in shapes:
        if tag == "circle":
            dots.append((float(a["cx"]), float(a["cy"]), float(a["r"])))
        elif tag == "line":
            x1, y1, x2, y2 = (float(a[k]) for k in ("x1", "y1", "x2", "y2"))
            dots += [(x1 + (x2 - x1) * n / 100, y1 + (y2 - y1) * n / 100, 1) for n in range(101)]
    labels = [(a, text) for tag, a, text in shapes if tag == "text"]
    assert len(labels) == 15  # the claim, its garage, its earlier claim, 11 confirmed and "6 more"
    for a, text in labels:
        size = float(a["font-size"])
        width = 0.55 * size * len(text)  # about the width of the letters on screen
        left = float(a["x"]) - width * {"middle": 0.5, "end": 1}.get(a.get("text-anchor"), 0)
        top, bottom = float(a["y"]) - 0.8 * size, float(a["y"])
        for x, y, r in dots:
            across = max(left - x, 0, x - left - width)
            down = max(top - y, 0, y - bottom)
            assert across**2 + down**2 >= r**2, f"{text} is covered at {x:.0f}, {y:.0f}"
