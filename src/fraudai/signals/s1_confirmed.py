"""S1: is an unusually high share of a claim's connected claims already confirmed?

It describes a claim's surroundings, not the person who made it.
"""

import math

import neo4j

from fraudai.graph.load import read_cypher
from fraudai.signals import COULD_NOT_CHECK, FLAGGED, NOTHING_FOUND, Finding

INNOCENT_EXPLANATION = (
    "A busy garage or broker is linked to many claims, "
    "so some links to confirmed cases are expected."
)


def judge(checked: int, confirmed: list[dict], usual: float, times_usual: int) -> Finding:
    """Turn one claim's counts into a result a reader can check."""
    evidence = {"checked": checked, "confirmed": confirmed, "usual_rate": usual}
    if checked == 0:
        reason = "None of the connected claims has been checked yet."
        return Finding(COULD_NOT_CHECK, None, reason, evidence)
    share = len(confirmed) / checked
    cutoff = times_usual * usual
    # isclose, because 3 * 0.05 is stored as slightly more than 0.15.
    flagged = len(confirmed) > 0 and (share >= cutoff or math.isclose(share, cutoff))
    reason = (
        f"{len(confirmed)} of {checked} checked {'claim' if checked == 1 else 'claims'} "
        f"connected to this one ({share:.0%}) {'is' if len(confirmed) == 1 else 'are'} "
        f"confirmed in the simulated data. The usual rate is {usual:.0%}. "
        f"This is {'at or above' if flagged else 'below'} the cut-off of "
        f"{times_usual} times the usual rate."
    )
    return Finding(FLAGGED if flagged else NOTHING_FOUND, share, reason, evidence)


def s1_confirmed(
    transaction: neo4j.Transaction,
    checked: set[str],
    confirmed: set[str],
    hidden: set[str],
    times_usual: int,
) -> dict[str, Finding]:
    """A finding for every claim in the graph.

    `checked` holds training claims only, and `confirmed` is the part of it found to be fraud.
    `hidden` holds the claims being tested. If one is in `checked`, its answer has leaked.
    """
    if leaked := checked & hidden:
        raise ValueError(f"{len(leaked)} claims being tested are in the checked list")
    if confirmed - checked:
        raise ValueError("every confirmed claim must also be in the checked list")
    usual = len(confirmed) / len(checked) if checked else 0.0
    rows = transaction.run(
        read_cypher("s1_confirmed.cypher"), checked=list(checked), confirmed=list(confirmed)
    )
    findings = {}
    for row in rows:
        # Sorted, so the same data always gives the same evidence.
        cases = sorted(
            (
                {
                    "claim": c["claim"],
                    "through": sorted(c["through"], key=lambda p: (p["kind"], p["id"])),
                }
                for c in row["confirmed"]
            ),
            key=lambda case: case["claim"],
        )
        findings[row["claim"]] = judge(row["checked"], cases, usual, times_usual)
    return findings
