"""S4: is the claim large compared with what the car is worth?"""

import pandas as pd

from fraudai.signals import COULD_NOT_CHECK, FLAGGED, NOTHING_FOUND, Finding

INNOCENT_EXPLANATION = (
    "An older car can be worth little but still cost a lot to repair. On a third-party (TPL) "
    "policy, the claim may be for damage to others, so the value of this car says less."
)


def judge(amount: float, value: float, share_of_value: float) -> Finding:
    # Written this way round so that a missing number also counts as "could not check".
    if not (amount >= 0 and value > 0):
        known = {"amount": amount, "car_value": value}
        evidence = {name: None if pd.isna(n) else float(n) for name, n in known.items()}
        reason = "The claim amount or the car's value is missing or not usable."
        return Finding(COULD_NOT_CHECK, None, reason, evidence)
    share = float(amount / value)
    evidence = {"amount": float(amount), "car_value": float(value), "share": share}
    flagged = share >= share_of_value
    reason = (
        f"The claim is for {amount:,.2f} and the car is worth {value:,.2f}, so the claim is "
        f"{share:.1%} of the car's value. This is {'at or above' if flagged else 'below'} the "
        f"cut-off of {share_of_value:.0%}."
    )
    return Finding(FLAGGED if flagged else NOTHING_FOUND, share, reason, evidence)


def s4_amount(claims: pd.DataFrame, share_of_value: float) -> dict[str, Finding]:
    """A finding for every claim."""
    rows = claims[["ClaimID", "ClaimAmountOrig", "ValueCar"]].itertuples(index=False)
    return {claim: judge(amount, value, share_of_value) for claim, amount, value in rows}
