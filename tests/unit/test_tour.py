"""The tour's sample files are in Git, so they must hold totals only (decision 54)."""

import json
import re

from fraudai.reports.tour import RUN, SAMPLE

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
