"""The demo must work from a fresh copy, so this uses only files that are in Git."""

import json
import shutil
import webbrowser

import psycopg
import pytest

from fraudai.reports import demo


def test_the_demo_shows_both_datasets_and_writes_every_report(tmp_path, capsys, monkeypatch):
    def refuse(*arguments, **options):
        raise AssertionError("the demo must not need a database")

    monkeypatch.setattr(psycopg, "connect", refuse)
    monkeypatch.delenv("CI", raising=False)
    opened = []
    monkeypatch.setattr(webbrowser, "open", opened.append)
    demo.main(output=tmp_path, tour=tmp_path / "tour")
    shown = capsys.readouterr().out
    assert "All data is simulated" in shown
    assert "does not work out the ranking again" in shown
    lines = [line.split() for line in shown.splitlines()]
    # The saved results in docs/model-document.md, to the nearest whole number.
    assert ["Claim", "details", "36%", "24%"] in lines
    assert ["Adding", "confirmed", "cases", "too", "52%", "22%"] in lines
    assert "changed after locking" in shown
    assert len(list(tmp_path.glob("*.html"))) == 4
    assert opened == [(tmp_path / "tour" / "index.html").as_uri()]


def test_the_tour_is_built_but_not_opened_on_githubs_computer(tmp_path, monkeypatch):
    monkeypatch.setenv("CI", "true")
    opened = []
    monkeypatch.setattr(webbrowser, "open", opened.append)
    demo.main(output=tmp_path, tour=tmp_path / "tour")
    assert (tmp_path / "tour" / "index.html").is_file()
    assert opened == []


def test_only_the_claim_amount_differs_in_the_changed_copy():
    pack = demo.sample_packs()[0]
    before, after = pack.read(), json.loads(demo.with_changed_amount(pack).content)
    after["claim"][1]["value"] -= 1
    assert after["claim"][1]["value"] == pytest.approx(before["claim"][1]["value"])
    after["claim"][1] = before["claim"][1]
    assert after == before


def test_a_damaged_sample_stops_the_demo(tmp_path):
    shutil.copy(demo.SAMPLE / "comparison.csv", tmp_path)
    text = (demo.SAMPLE / "packs.json").read_text("utf-8")
    (tmp_path / "packs.json").write_text(text.replace("2692_11", "2692_12"), "utf-8")
    with pytest.raises(ValueError, match="changed after locking"):
        demo.main(tmp_path, tmp_path / "reports", tmp_path / "tour")
    assert not (tmp_path / "reports").exists()
    assert not (tmp_path / "tour").exists()


def test_the_sample_holds_nothing_from_the_sealed_pair():
    packs = demo.sample_packs()
    assert {p.read()["source"]["dataset"] for p in packs} == {"46_network", "46_no_network"}
    assert all(p.pack_id.startswith("46_") for p in packs)
