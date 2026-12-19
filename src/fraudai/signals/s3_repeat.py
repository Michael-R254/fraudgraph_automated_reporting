"""S3: was there an earlier claim on the same policy shortly before this one?

It only looks back, because later claims are not known when a claim arrives.
"""

import pandas as pd

from fraudai.signals import COULD_NOT_CHECK, FLAGGED, NOTHING_FOUND, Finding

INNOCENT_EXPLANATION = "Bad luck, or a driver who covers many miles, can lead to repeat claims."


def s3_repeat(claims: pd.DataFrame, years: int) -> dict[str, Finding]:
    """A finding for every claim. ClaimDate is in years since the policy started."""
    period = "year" if years == 1 else f"{years} years"
    policies = {
        policy: list(zip(rows["ClaimID"], rows["ClaimDate"], strict=True))
        for policy, rows in claims.groupby("ContractID")
    }
    findings = {}
    for claim, policy, date in claims[["ClaimID", "ContractID", "ClaimDate"]].itertuples(
        index=False
    ):
        if pd.isna(policy) or pd.isna(date):
            reason = "The policy or the claim date is missing."
            findings[claim] = Finding(COULD_NOT_CHECK, None, reason, {"earlier": []})
            continue
        others = [(other, when) for other, when in policies[policy] if other != claim]
        earlier = [
            {"claim": other, "years_before": float(date - when)}
            for other, when in others
            if 0 < date - when <= years
        ]
        earlier.sort(key=lambda e: (e["years_before"], e["claim"]))
        evidence = {"earlier": earlier}
        if earlier:
            count = f"{len(earlier)} earlier {'claim' if len(earlier) == 1 else 'claims'}"
            reason = f"There {'was' if len(earlier) == 1 else 'were'} {count} on the same policy "
            reason += f"in the {period} before this one."
            findings[claim] = Finding(FLAGGED, 1.0, reason, evidence)
        elif any(pd.isna(when) for _, when in others):
            reason = "Another claim on the same policy has no date, so it may have been recent."
            findings[claim] = Finding(COULD_NOT_CHECK, None, reason, evidence)
        else:
            reason = f"No earlier claim on the same policy in the {period} before this one."
            findings[claim] = Finding(NOTHING_FOUND, 0.0, reason, evidence)
    return findings
