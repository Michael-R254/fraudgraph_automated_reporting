"""How the findings on one claim fit together: which are strong, weak, repeated or point away.

Fixed sentences, chosen by code and filled in from the locked pack (decision 59). The LLM never
writes or sees them. Each names the evidence it comes from.
"""

import math
import re

from fraudai.evidence.pack import INPUTS
from fraudai.signals import COULD_NOT_CHECK, FLAGGED, NOTHING_FOUND

# A flagged signal and the model input that measures the same thing.
SAME_FACT = {
    "S1": ("from_training",),
    "S2": ("connected_through_people", "connections_below_usual"),
    "S3": ("earlier_claim_within_a_year",),
    "S4": ("amount_over_car_value",),
}


def _note(text: str, *ids: str) -> dict:
    return {"text": text, "ids": ids}


def s2_triggers(signal: dict) -> tuple[bool, bool]:
    """Which of S2's two checks reached its cut-off: (shares many people, few connections)."""
    if signal["status"] != FLAGGED:
        return False, False
    return "at or above" in signal["reason"], "at or beyond" in signal["reason"]


def _s1_strength(s1: dict, s2: dict) -> list[dict]:
    cases, checked = s1["evidence"]["confirmed"], s1["evidence"]["checked"]
    notes = []
    shared = set.intersection(*({p["id"] for p in case["through"]} for case in cases))
    if len(cases) > 1 and shared:
        through = " and ".join(sorted(shared))
        text = f"All {len(cases)} confirmed claims are linked through {through}. "
        notes.append(_note(text + "Treat them as one connection, not as separate signs.", "S1"))
    # The cut-off is a setting, so it is read from the reason locked in the pack.
    if cutoff := re.search(r"cut-off of (\d+) times the usual rate", s1["reason"]):
        fewer = (len(cases) - 1) / checked
        needed = int(cutoff[1]) * s1["evidence"]["usual_rate"]
        # isclose, as in S1 itself, because 3 * 0.05 is stored as slightly more than 0.15.
        if len(cases) == 1 or (fewer < needed and not math.isclose(fewer, needed)):
            text = (
                "Links to confirmed cases is a weaker sign here. "
                "With one fewer confirmed claim, it would not be flagged."
            )
        else:
            text = (
                "Links to confirmed cases does not rest on a single case. "
                "With one fewer confirmed claim, it would still be flagged."
            )
        notes.append(_note(text, "S1"))
    total, usual = s2["evidence"].get("total"), s2["evidence"].get("usual_total")
    if total is not None and usual is not None:
        counts = f"This claim has {total} connected claims, and {usual:g} is usual"
        if total > usual:
            text = f"{counts}, so a busy garage or broker is a possible explanation."
        else:
            text = f"{counts}, so the counts do not support a busy garage or broker as the reason."
        notes.append(_note(text, "S1", "S2"))
    return notes


def together(pack: dict) -> list[dict]:
    """What a reader should know before adding the flagged signals up."""
    signals = {s["id"]: s for s in pack["signals"]}
    notes = []
    if signals["S1"]["status"] == FLAGGED and signals["S1"]["evidence"].get("confirmed"):
        notes += _s1_strength(signals["S1"], signals["S2"])
    cover = next((f for f in pack["claim"] if f["name"] == "Type of cover"), None)
    if signals["S4"]["status"] == FLAGGED and cover and cover["value"] == "TPL":
        text = (
            "The cover is third-party (TPL), so the claim may be for damage to others. "
            "Comparing it with this car's value then says less."
        )
        notes.append(_note(text, "S4", cover["id"]))
    for key, inputs in SAME_FACT.items():
        names = {INPUTS[name][0] for name in inputs}
        same = [r["id"] for r in pack["reasons"] if r["name"] in names and r["push"] > 0]
        if signals[key]["status"] == FLAGGED and same:
            text = f"{key} and {' and '.join(same)} measure the same thing. Count them once."
            notes.append(_note(text, key, *same))
    return notes


def pointing_away(pack: dict) -> list[dict]:
    """What does not support a closer look. A signal that could not be checked is not here."""
    quiet = [s for s in pack["signals"] if s["status"] == NOTHING_FOUND]
    notes = []
    if quiet:
        names = ", ".join(s["name"] for s in quiet)
        notes.append(_note(f"Nothing found: {names}.", *(s["id"] for s in quiet)))
    for r in pack["reasons"]:
        if r["push"] < 0:
            text = (
                f"{r['name']}: {r['value']}, against {r['typical_checked_claim']} "
                "for a typical checked claim. This lowered the score."
            )
            notes.append(_note(text, r["id"]))
    if unchecked := [s for s in pack["signals"] if s["status"] == COULD_NOT_CHECK]:
        names = ", ".join(s["name"] for s in unchecked)
        text = f"Could not check: {names}. This counts neither for nor against the claim."
        notes.append(_note(text, *(s["id"] for s in unchecked)))
    return notes
