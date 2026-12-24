import dataclasses
import re
from html import unescape

import pytest

from fraudai.evidence.pack import INPUTS, NOTES, SIGNALS, lock
from fraudai.reports.demo import sample_packs
from fraudai.reports.llm import FAILED, WRITTEN, Summary
from fraudai.reports.render import GENERIC, KINDS, report, save, shown
from fraudai.settings import load_settings

RUN = {
    "run_id": 7,
    "saved": "2026-12-20 10:00 UTC",
    "dataset": "x",
    "data_fingerprint": "abc",
    "answers_fingerprint": "def",
    "settings": dataclasses.asdict(load_settings()),
    "code_version": "c" * 40,
    "unsaved_code": False,
}


def facts(**signals):
    """A small pack. Pass a signal, such as S1={"status": "flagged"}, to change it."""
    evidence = {
        "S1": {"checked": 2, "confirmed": []},
        "S2": {"total": 24, "usual_total": 26, "through_people": []},
        "S3": {"earlier": []},
        "S4": {},
    }
    return {
        "claim": [
            {"id": "C1", "name": "Claim", "value": "A1"},
            {"id": "C2", "name": "Claim amount", "value": 1234.5},
            {"id": "C3", "name": "Broker", "value": None},
        ],
        "ranking": [
            {"id": "K1", "name": "Place on the list", "value": 3},
            {"id": "K2", "name": "Score", "value": 0.75},
            {"id": "K3", "name": "New claims ranked", "value": 1465},
            {"id": "K4", "name": "Claims sent for review", "value": 147},
        ],
        "reasons": [
            {
                "id": "R1",
                "name": "Car value",
                "value": "9,999.00",
                "typical_checked_claim": "13,789.00",
                "effect": "raised the score",
                "push": 0.5,
            }
        ],
        "signals": [
            {
                "id": key,
                "name": name,
                "status": "nothing found",
                "score": 0.0,
                "reason": f"Reason for {key}.",
                "innocent_explanation": innocent,
                "evidence": evidence[key],
            }
            | signals.get(key, {})
            for key, (name, innocent) in SIGNALS.items()
        ],
        "gaps": [],
        "notes": [{"id": f"N{n}", "text": t} for n, t in enumerate(NOTES, start=1)],
        "source": {"dataset": "x", "data_fingerprint": "abc"},
    }


CONFIRMED = [
    {"claim": "B1", "through": [{"kind": "Garage", "id": "Garage 1"}]},
    {
        "claim": "B2",
        "through": [{"kind": "Garage", "id": "Garage 1"}, {"kind": "Person", "id": "Person 2"}],
    },
]


def page(pack, kind="investigator", **run):
    return report(kind, lock("x/A1", pack), RUN | run, decisions=[])


def figures(html):
    """Every marked figure, as a reader sees it: {"C2": {"1,234.50"}, ...}."""
    found = {}
    for name, text in re.findall(r'data-fact="([^"]+)"[^>]*>([^<]*)<', html):
        found.setdefault(name, set()).add(unescape(text))
    return found


def check_shared_figures(locked, run):
    """Every figure in every report is the one in the pack, so they also match each other."""
    pack = locked.read()
    wanted = {f["id"]: {shown(f["value"])} for f in pack["claim"] + pack["ranking"]}
    for r in pack["reasons"]:
        wanted[f"{r['id']}.effect"] = {r["effect"].capitalize()}
        wanted[f"{r['id']}.value"] = {r["value"]}
        wanted[f"{r['id']}.typical"] = {r["typical_checked_claim"]}
    for s in pack["signals"]:
        wanted[f"{s['id']}.status"] = {s["status"].capitalize()}
        wanted[f"{s['id']}.reason"] = {s["reason"]}
        wanted[f"{s['id']}.innocent"] = {s["innocent_explanation"]}
    kinds = (*KINDS, GENERIC)
    found = {kind: figures(report(kind, locked, run, decisions=[])) for kind in kinds}
    assert found["investigator"] == found["auditor"] == found[GENERIC] == wanted
    assert found["handler"].items() <= wanted.items()
    assert {"K1", "K3", "K4", "C2", "S1.status", "S4.status"} <= set(found["handler"])


def section(html, title):
    return html.split(f"<h2>{title}</h2>")[1].split("</section>")[0]


def test_every_part_is_shown_without_an_llm():
    html = page(facts())
    assert "Summary unavailable" in html
    assert "All data is simulated." in html
    assert "A person decides what happens next." in html
    assert "1,234.50" in html
    assert "None recorded" in section(html, "Claim facts and source")  # no broker
    assert html.count("Possible innocent explanation") == 4
    for _, innocent in SIGNALS.values():
        assert innocent.split("'")[0] in html
    assert "fraud" not in html.lower()
    assert "guilty" not in html.lower()


def test_every_evidence_id_in_the_report_exists_in_the_pack():
    pack = facts(S1={"status": "flagged", "evidence": {"checked": 2, "confirmed": CONFIRMED}})
    parts = ("claim", "ranking", "reasons", "signals", "gaps", "notes")
    known = {item["id"] for part in parts for item in pack[part]}
    cited = set(re.findall(r"\b[CKRSGN]\d\b", page(pack)))
    assert cited == known


def test_no_signal_flagged_is_said_plainly():
    assert "No signal is flagged." in page(facts())
    assert "No signal is flagged." not in page(facts(S4={"status": "flagged"}))


def test_could_not_check_looks_different_from_nothing_found():
    pack = facts(S1={"status": "could not check", "score": None})
    pack["gaps"] = [{"id": "G1", "text": "Links could not be checked."}]
    html = page(pack)
    assert html.count('class="signal could-not-check"') == 1
    assert html.count('class="signal nothing-found"') == 3
    assert "Links could not be checked." in section(html, "What we could not check")
    assert "All four signals could be checked" not in html
    assert "Find the missing details" in section(html, "Suggested first checks")
    assert "All four signals could be checked" in page(facts())


@pytest.mark.parametrize("kind", ["investigator", "auditor", GENERIC])
def test_connections_never_say_none_when_they_could_not_be_checked(kind):
    """It said "No connected claim is confirmed [S1]" even when S1 could not be checked."""
    title = "Connections" if kind != GENERIC else "Connected claims"
    unchecked = facts(S1={"status": "could not check", "score": None})
    table = section(page(unchecked, kind), title)
    assert "No connected claim is confirmed" not in table
    assert "Could not check:</strong> Links to confirmed cases." in table
    assert "No connected claim is confirmed" in section(page(facts(), kind), title)


def test_a_summary_that_would_fail_its_checks_is_never_shown():
    """Whoever made it. The page checks it again."""
    bad = Summary(WRITTEN, ("The garage is well known for problems. [S1]",), 1, "m", "p")
    for kind in KINDS:
        html = report(kind, lock("x/A1", facts()), RUN, bad, [])
        assert "well known" not in html
        assert f"Written by code from the evidence below, not by an LLM. {FAILED}" in html


def test_every_flagging_report_says_how_far_to_trust_the_score():
    for kind in KINDS:
        limits = page(facts(), kind).split("How far to trust this")[1]
        assert "not the chance that anything is wrong" in limits
        assert "were not confirmed cases" in limits


def test_a_claim_linked_in_two_ways_is_one_row():
    people = [{"claim": "B2", "people": ["Person 2"]}, {"claim": "B3", "people": ["Person 9"]}]
    pack = facts(
        S1={"status": "flagged", "evidence": {"checked": 2, "confirmed": CONFIRMED}},
        S2={"evidence": {"total": 24, "usual_total": 26, "through_people": people}},
        S3={"evidence": {"earlier": [{"claim": "A0", "years_before": 0.25}]}},
    )
    html = page(pack)
    table = section(html, "Connections")
    assert table.count("<tr>") == 5  # the heading, B1, B2, B3 and A0
    assert "S1, S2</td><td>B2</td><td>Garage 1, Person 2</td>" in table
    assert "Same policy, 0.25 years before" in table
    assert table.count("Confirmed in the simulated data") == 2
    assert "It links to 2 of the 2 confirmed claims." in section(html, "Suggested first checks")


def test_text_in_the_data_cannot_act_as_code():
    pack = facts(S2={"reason": "<script>alert(1)</script>"})
    pack["claim"][0]["value"] = '"><img src=x onerror=alert(1)>'
    html = page(pack)
    assert "<script" not in html
    assert "<img" not in html
    assert "&lt;script&gt;" in html


def test_a_changed_pack_gets_no_report(tmp_path):
    locked = lock("x/A1", facts())
    changed = dataclasses.replace(locked, content=locked.content.replace("1234.5", "99.5"))
    with pytest.raises(ValueError, match="changed after locking"):
        save(changed, tmp_path)
    assert not list(tmp_path.iterdir())


def test_a_report_cannot_be_saved_in_another_folder(tmp_path):
    with pytest.raises(ValueError, match="pack ID"):
        save(lock("../../x/A1", facts()), tmp_path)
    assert save(lock("x/A1", facts()), tmp_path).name == "x_A1_v1_investigator.html"


@pytest.mark.parametrize("locked", sample_packs(), ids=lambda p: p.pack_id)
def test_every_figure_matches_in_all_three_reports(locked):
    check_shared_figures(locked, RUN)


@pytest.mark.parametrize("kind", ["handler", "auditor", GENERIC])
def test_the_other_reports_are_safe_and_complete_without_an_llm(kind):
    pack = facts(
        S1={"status": "could not check", "score": None},
        S2={"status": "flagged", "reason": "<script>alert(1)</script>"},
    )
    pack["gaps"] = [{"id": "G1", "text": "Links could not be checked."}]
    html = page(pack, kind)
    assert "Summary unavailable" in html
    assert "All data is simulated." in html
    assert "A person decides what happens next." in html
    assert "Links could not be checked." in section(html, "What we could not check")
    assert "All four signals could be checked" not in html
    assert (html.count("could-not-check"), html.count("nothing-found")) == (
        page(facts(), kind).count("could-not-check") + 1,
        page(facts(), kind).count("nothing-found") - 2,
    )
    assert "<script" not in html
    assert "&lt;script&gt;" in html
    for word in ("fraudulent", "guilty", "reject"):
        assert word not in html.lower()
    known = {i["id"] for p in pack.values() if isinstance(p, list) for i in p}
    assert set(re.findall(r"\b[CKRSGN]\d\b", html)) <= known


def test_the_handler_is_told_what_to_do_by_the_agreed_rule():
    def action(**signals):
        return section(page(facts(**signals), "handler"), "What to do next")

    look = "Check the details listed below against the claim form."
    pass_on = "Pass this claim to an investigator"
    missing = "Find the missing details"
    for signal in SIGNALS:
        evidence = {"evidence": {"checked": 2, "confirmed": CONFIRMED}} if signal == "S1" else {}
        text = action(**{signal: {"status": "flagged"} | evidence})
        assert (pass_on in text, look in text, missing in text) == (True, False, False)
        assert f"[{signal}]" in text
    text = action()
    assert (pass_on in text, look in text, missing in text) == (False, True, False)
    assert "[C2, C3, R1]" in text  # exactly the details the page lists
    text = action(S1={"status": "could not check", "score": None})
    assert (pass_on in text, look in text, missing in text) == (False, True, True)


def test_the_auditor_sees_the_run_and_what_was_not_done():
    locked = lock("x/A1", facts(S1={"status": "could not check", "score": None}))
    html = report("auditor", locked, RUN, decisions=[])
    for value in ("2026-12-20 10:00 UTC", "c" * 40, locked.fingerprint, "s2_times_fewer"):
        assert value in html
    assert "not run for this report" in html
    assert "fraudai.audit.store 7 x/A1" in html
    assert "No decision recorded" in section(html, "Human decision")
    assert "Signal score: could not check" in html
    assert locked.content in unescape(html)
    unsaved = page(facts(), "auditor", unsaved_code=True)
    assert "cannot be rebuilt" in unsaved
    assert "fraudai.audit.store 7" not in unsaved
    with pytest.raises(ValueError, match="record of the run"):
        report("auditor", locked)


def test_the_auditor_report_is_right_that_age_and_gender_are_not_used():
    # test_packs.py checks that INPUTS is exactly what the model is given.
    assert not [name for name in INPUTS if re.search("AgePH|Gender", name)]


def test_the_auditor_sees_every_decision_and_never_mistakes_unknown_for_none():
    locked = lock("x/A1", facts())
    with pytest.raises(ValueError, match="needs the decisions"):
        report("auditor", locked, RUN)
    none = section(report("auditor", locked, RUN, decisions=[]), "Human decision")
    assert "No decision recorded" in none
    made = [
        {
            "decision_id": 4,
            "made": "2026-12-22 10:00:00 UTC",
            "decision": "confirm",
            "reviewer": "AB",
            "note": "Garage <b>links</b>",
        },
        {
            "decision_id": 9,
            "made": "2026-12-22 11:00:00 UTC",
            "decision": "dismiss",
            "reviewer": "CD",
            "note": "Repair estimate matches.",
        },
    ]
    html = section(report("auditor", locked, RUN, decisions=made), "Human decision")
    assert "No decision recorded" not in html
    assert html.index("D4") < html.index("D9")  # oldest first, so the last is current
    for value in ("Confirm", "Dismiss", "AB", "CD", "2026-12-22 11:00:00 UTC"):
        assert value in html
    assert "<b>" not in html
    assert "&lt;b&gt;links&lt;/b&gt;" in html
    for kind in ("investigator", "handler"):
        assert "Repair estimate" not in report(kind, locked, RUN, decisions=made)


def test_the_generic_version_has_every_fact_but_no_advice():
    pack = facts(
        S1={"status": "flagged", "evidence": {"checked": 2, "confirmed": CONFIRMED}},
        S3={"evidence": {"earlier": [{"claim": "A0", "years_before": 0.25}]}},
    )
    pack["reasons"].append(dict(pack["reasons"][0], id="R2", effect="lowered the score", push=-1))
    html = page(pack, GENERIC)
    assert "generic report" in html
    for _, innocent in SIGNALS.values():
        assert innocent.split("'")[0] in html  # all four, flagged or not
    assert "Lowered the score" in html
    assert "B2" in section(html, "Connected claims") and "A0" in section(html, "Connected claims")
    for advice in ("Suggested first checks", "What to do next", "Pass this claim", "No signal is"):
        assert advice not in html
        assert advice not in page(facts(), GENERIC)  # nothing flagged


def test_the_signal_strip_shows_every_result_and_tells_them_apart():
    pack = facts(S1={"status": "could not check", "score": None}, S4={"status": "flagged"})
    for kind in KINDS:
        strip = page(pack, kind).split('<ul class="strip"')[1].split("</ul>")[0]
        assert strip.count("<li") == 4
        assert strip.count('class="t-unchecked"') == 1
        assert strip.count('class="t-flagged"') == 1
        assert strip.count('class="t-clear"') == 2
        assert ">Could not check<" in strip and ">Nothing found<" in strip  # words, not only colour
    assert 'class="strip"' not in page(pack, GENERIC)  # decision 51: nothing tailored


def test_rows_that_say_the_same_thing_become_one_row_and_keep_every_claim():
    confirmed = [{"claim": c, "through": [{"kind": "Garage", "id": "Garage 1"}]} for c in "XYZ"]
    confirmed.append({"claim": "W", "through": [{"kind": "Garage", "id": "Garage 2"}]})
    pack = facts(
        S1={"status": "flagged", "evidence": {"checked": 9, "confirmed": confirmed}},
        S3={"evidence": {"earlier": [{"claim": "A0", "years_before": 0.25}]}},
    )
    for kind in ("investigator", "auditor", GENERIC):
        table = section(page(pack, kind), "Connections" if kind != GENERIC else "Connected claims")
        assert table.count("<tr>") == 4  # the heading, Garage 1, Garage 2 and A0
        assert "<td>3 claims: X, Y, Z</td><td>Garage 1</td>" in table
        assert "<td>W</td><td>Garage 2</td>" in table  # one claim: no count
        assert "<td>A0</td><td>Same policy, 0.25 years before</td>" in table
