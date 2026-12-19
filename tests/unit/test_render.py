import dataclasses
import re

import pytest

from fraudai.evidence.pack import NOTES, SIGNALS, lock
from fraudai.reports.render import investigator, save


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


def page(pack):
    return investigator(lock("x/A1", pack))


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
