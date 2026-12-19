"""S2: does a claim have far more or far fewer connections than similar claims?

No fraud answers are used. It describes a claim's surroundings, not the person who made it.
"""

from collections import defaultdict
from statistics import median

import neo4j

from fraudai.graph.load import read_cypher
from fraudai.signals import COULD_NOT_CHECK, FLAGGED, NOTHING_FOUND, Finding

INNOCENT_EXPLANATION = (
    "Family, friends or a regular driver can appear on several claims. "
    "A quiet garage or a simple accident leaves a claim with few connections."
)


def judge(
    claim: dict,
    similar_totals: list[int],
    similar_people: list[int],
    times_more: int,
    times_fewer: float,
    fewest_similar: int,
) -> Finding:
    """Turn one claim's counts into a result a reader can check.

    `similar_totals` holds the connected claims of every claim that also has, or also lacks, a
    broker. `similar_people` holds the claims reached through people, for every claim naming
    the same number of people. Both include this claim.
    """
    total, people = claim["total"], len(claim["through_people"])
    evidence = {
        key: claim[key] for key in ("total", "through_garage", "through_broker", "through_people")
    }
    if not claim["garages"]:
        reason = "No garage is recorded, so the connections cannot be counted fairly."
        return Finding(COULD_NOT_CHECK, None, reason, evidence)
    if min(len(similar_totals), len(similar_people)) < fewest_similar:
        reason = f"There are fewer than {fewest_similar} similar claims to compare with."
        return Finding(COULD_NOT_CHECK, None, reason, evidence)
    usual_total = median(similar_totals)
    usual_people = sum(similar_people) / len(similar_people)
    evidence |= {"usual_total": usual_total, "usual_through_people": usual_people}
    if usual_total == 0:
        reason = "Similar claims usually have no connections, so there is nothing to compare with."
        return Finding(COULD_NOT_CHECK, None, reason, evidence)

    # Compared as whole numbers, because a stored average can be very slightly too high.
    far_more = people > 0 and people * len(similar_people) >= times_more * sum(similar_people)
    far_fewer = total * times_fewer <= usual_total
    broker = "with" if claim["brokers"] else "without"
    reason = (
        f"Connected to {_claims(total)}. The usual number for claims {broker} a broker is "
        f"{usual_total:g}. This is {'at or beyond' if far_fewer else 'not beyond'} the cut-off "
        f"of {times_fewer:g} times fewer. "
    )
    if claim["people_named"]:
        reason += (
            f"It shares people with {_claims(people)}. The average for claims naming as many "
            f"people is {usual_people:.1f}. This is {'at or above' if far_more else 'below'} "
            f"the cut-off of {times_more} times the average."
        )
    else:
        reason += "It names no other people, so there are no shared people to count."
    status = FLAGGED if far_more or far_fewer else NOTHING_FOUND
    return Finding(status, total / usual_total, reason, evidence)


def _claims(count: int) -> str:
    return f"{count} other {'claim' if count == 1 else 'claims'}"


def read_counts(transaction: neo4j.Transaction) -> list[dict]:
    """Every claim's connections, in a fixed order so the same data gives the same evidence."""
    claims = [row.data() for row in transaction.run(read_cypher("s2_connections.cypher"))]
    for claim in claims:
        for other in claim["through_people"]:
            other["people"].sort()
        claim["through_people"].sort(key=lambda other: other["claim"])
    return sorted(claims, key=lambda claim: claim["claim"])


def s2_connections(
    claims: list[dict], times_more: int, times_fewer: float, fewest_similar: int
) -> dict[str, Finding]:
    """A finding for every claim from `read_counts`."""
    totals, people = defaultdict(list), defaultdict(list)
    for claim in claims:
        if claim["garages"]:  # without one, the count is too low to be a fair comparison
            totals[claim["brokers"] > 0].append(claim["total"])
            people[claim["people_named"]].append(len(claim["through_people"]))
    return {
        claim["claim"]: judge(
            claim,
            totals[claim["brokers"] > 0],
            people[claim["people_named"]],
            times_more,
            times_fewer,
            fewest_similar,
        )
        for claim in claims
    }
