"""The LLM is always replaced here by a pretend one, so no model is needed."""

import json
import urllib.error

import pytest

from fraudai.reports import llm
from fraudai.reports.check import check
from fraudai.reports.demo import sample_packs
from fraudai.reports.llm import FAILED, OFF, UNREACHABLE, WRITTEN, Summary, summarise
from fraudai.reports.render import KINDS, report
from tests.unit.test_render import RUN

LOCKED = sample_packs()[1]  # claim 3120_12
PACK = LOCKED.read()
GOOD = {
    "S1": "Links to confirmed cases is flagged",  # the full stop is added
    "S2": "Unusual connections is flagged, with 17 other claims when 26 is usual.",
    "S3": "Repeat claims is flagged.",
    "R1": "Share of connected, checked claims that are confirmed is 64.7%.",
    "innocent": "A busy garage is linked to many claims.",
}
BAD = GOOD | {"R1": "Share of connected, checked claims that are confirmed is 65%."}
SHORT = {slot: GOOD[slot] for slot in ("S1", "S2", "S3")}
EXTRA = GOOD | {"C2": "The claim amount is 679.90."}


@pytest.fixture
def pretend(monkeypatch):
    """Give the replies the model should make. Returns what it was sent."""

    def start(*replies):
        sent, waiting = [], list(replies)

        def request(path, body=None):
            if path == "/api/tags":
                return {"models": [{"name": llm.MODEL, "digest": "abcdef0123456789"}]}
            sent.append(json.loads(json.dumps(body)))
            reply = waiting.pop(0)
            if isinstance(reply, Exception):
                raise reply
            content = reply if isinstance(reply, str) else json.dumps(reply)
            return {"message": {"content": content}}

        monkeypatch.setattr(llm, "_request", request)
        return sent

    return start


def test_a_good_reply_is_used_and_only_the_pack_is_sent(pretend):
    sent = pretend(GOOD)
    summary = summarise(PACK)
    assert (summary.status, summary.attempts) == (WRITTEN, 1)
    assert summary.lines[0] == "Links to confirmed cases is flagged. [S1]"
    assert check("\n".join(summary.lines), PACK) == []
    assert summary.model == f"{llm.MODEL} (abcdef012345)"
    assert (sent[0]["options"]["temperature"], sent[0]["think"]) == (0, False)


def test_a_blocked_reply_is_explained_and_tried_again(pretend):
    sent = pretend(BAD, "not JSON", GOOD)
    summary = summarise(PACK)
    assert (summary.status, summary.attempts) == (WRITTEN, 3)
    assert summary.problems == (["number"], ["format"])
    assert "R1: 65% is not in R1" in sent[1]["messages"][-1]["content"]


def test_blocked_wording_is_never_kept(pretend):
    sent = pretend(BAD, BAD, BAD)
    summary = summarise(PACK)
    assert (summary.status, summary.lines, len(sent)) == (FAILED, (), llm.ATTEMPTS)
    for kind in KINDS:
        html = report(kind, LOCKED, RUN, summary, [])
        assert "Summary unavailable.</strong> The wording did not pass its checks." in html
        assert "65%." not in html.split("Summary")[1]


@pytest.mark.parametrize(
    "reply", ["", "[]", "{}", "null", json.dumps(GOOD)[:-9], json.dumps(SHORT), json.dumps(EXTRA)]
)
def test_a_broken_short_or_longer_reply_is_not_used(pretend, reply):
    pretend(reply, reply, reply)
    assert summarise(PACK).status == FAILED


@pytest.mark.parametrize(
    "problem",
    [urllib.error.URLError("refused"), TimeoutError(), ConnectionResetError(), LookupError()],
)
def test_reports_are_still_made_when_the_llm_cannot_be_used(pretend, problem):
    pretend(problem)
    summary = summarise(PACK)
    assert summary.status == UNREACHABLE
    for kind in KINDS:
        html = report(kind, LOCKED, RUN, summary, [])
        assert "Summary unavailable.</strong> The LLM could not be used." in html
        assert "Why this claim was picked" in html or "What raised the score" in html


def test_a_model_that_is_not_downloaded_gives_no_summary(monkeypatch):
    monkeypatch.setattr(llm, "_request", lambda path, body=None: {"models": []})
    assert summarise(PACK).status == UNREACHABLE


def test_the_three_reports_show_the_same_labelled_summary(pretend):
    pretend(GOOD)
    summary = summarise(PACK)
    for kind in KINDS:
        html = report(kind, LOCKED, RUN, summary, [])
        assert 'Links to confirmed cases is flagged. <span class="id">[S1]</span>' in html
        assert "Written by an LLM" in html
        assert "cannot judge meaning" in html
        assert "Summary unavailable" not in html
    auditor = report("auditor", LOCKED, RUN, summary, [])
    assert f"Prompt version: {llm.prompt_version()}" in auditor
    assert "No LLM was asked" in report("auditor", LOCKED, RUN, decisions=[])
    assert OFF in report("handler", LOCKED, RUN)


def test_llm_text_cannot_act_as_code():
    # The checker blocks this first. The page must be safe even if it did not.
    html = report("handler", LOCKED, RUN, Summary(WRITTEN, ("<script>x</script>. [C2]",)))
    assert "<script" not in html


def test_the_model_is_only_reached_on_this_computer():
    assert llm.ADDRESS.startswith("http://127.0.0.1:")


def test_code_decides_what_the_summary_covers():
    """Left to choose, the model listed the easiest facts and passed every check."""
    packs = {p.pack_id.split("/")[1]: p.read() for p in sample_packs()}
    assert list(llm.plan(packs["3120_12"])) == ["S1", "S2", "S3", "R1", "innocent"]
    assert list(llm.plan(packs["2692_11"])) == ["S1", "R1", "R2", "R3", "innocent"]
    assert list(llm.plan(packs["9396_11"])) == ["R1", "R2", "R3", "R4"]  # nothing flagged
    everything = PACK | {"signals": [s | {"status": "flagged"} for s in PACK["signals"]]}
    assert list(llm.plan(everything)) == ["S1", "S2", "S3", "S4", "innocent"]


def test_the_llm_is_only_given_the_check_that_set_off_the_flag():
    """Given both S2 checks, it once blamed the wrong one."""
    fewer = next(s for s in PACK["signals"] if s["id"] == "S2")
    reason, innocent = llm.why_flagged(fewer)
    assert reason.startswith("Connected to 17 other claims.")
    assert "shares people" not in reason
    assert innocent.startswith("A quiet garage")
    more = fewer | {
        "reason": "Connected to 34 other claims. The usual number for claims without a broker is "
        "26. This is not beyond the cut-off of 1.5 times fewer. It shares people with 3 other "
        "claims. The average for claims naming as many people is 0.9. This is at or above the "
        "cut-off of 3 times the average."
    }
    reason, innocent = llm.why_flagged(more)
    assert reason.startswith("It shares people with 3 other claims.")
    assert "34" not in reason
    assert innocent.startswith("Family, friends")
