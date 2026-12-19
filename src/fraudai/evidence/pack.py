"""Evidence packs: the fixed facts behind a claim's place on the review list (decision 38).

A pack is locked as text with a fingerprint. New facts make a new version, and the old one stays.

See an example (databases must be running):  uv run python -m fraudai.evidence.pack
"""

import hashlib
import json
from dataclasses import dataclass

import numpy as np
import pandas as pd

from fraudai.db import connect_neo4j
from fraudai.ranking.model import Review, read_s2, review
from fraudai.settings import load_settings
from fraudai.signals import COULD_NOT_CHECK, s1_confirmed, s2_connections, s3_repeat, s4_amount

REASONS_UP, REASONS_DOWN = 3, 1
CLAIM_FACTS = {
    "Claim": "ClaimID",
    "Claim amount": "ClaimAmountOrig",
    "Car value": "ValueCar",
    "Car age in years": "AgeCar",
    "Type of cover": "Coverage",
    "Contracts the policyholder has": "NrContractsPH",
    "Other people named": "nPersons",
    "Garage": "Garage",
    "Broker": "Broker",
}
SIGNALS = {
    "S1": ("Links to confirmed cases", s1_confirmed.INNOCENT_EXPLANATION),
    "S2": ("Unusual connections", s2_connections.INNOCENT_EXPLANATION),
    "S3": ("Repeat claims", s3_repeat.INNOCENT_EXPLANATION),
    "S4": ("High claim for the car", s4_amount.INNOCENT_EXPLANATION),
}
NOTES = [
    "All data is simulated.",
    "This claim was picked for a person to review. A person decides what happens next.",
    "The reasons show how the model worked out the score. They are not suspicious in themselves.",
]
# Model input -> what it is called in a pack, and how its numbers are shown.
AMOUNT, COUNT, YES_NO, SHARE, WORD = "amount", "count", "yes or no", "share", "word"
INPUTS = {
    "ClaimAgeOrig": ("Months from contract start to the incident (ClaimAgeOrig)", COUNT),
    "ClaimDate": ("Years from contract start to the incident (ClaimDate)", COUNT),
    "NrContractsPH": ("Contracts the policyholder has", COUNT),
    "BonusMalus": ("Bonus-malus level", COUNT),
    "AgeCar": ("Car age in years", COUNT),
    "nPersons": ("Other people named", COUNT),
    "log_amount": ("Claim amount", AMOUNT),
    "log_car_value": ("Car value", AMOUNT),
    "amount_over_car_value": ("Claim amount as a share of the car's value", SHARE),
    "earlier_claim_within_a_year": ("Earlier claim on the policy within a year", YES_NO),
    "has_broker": ("Has a broker", YES_NO),
    "Police": ("Police involved", WORD),
    "Coverage": ("Type of cover", WORD),
    "Fuel": ("Fuel", WORD),
    "connections_above_usual": ("How far connections are above usual", SHARE),
    "connections_below_usual": ("How far connections are below usual", SHARE),
    "connected_through_people": ("Claims connected through people", COUNT),
    "from_training": ("Share of connected, checked claims that are confirmed", SHARE),
}


@dataclass(frozen=True)
class LockedPack:
    pack_id: str  # dataset and claim, such as 46_network/1124_11
    version: int
    content: str  # the pack as text, so it cannot be changed by accident
    fingerprint: str

    def read(self) -> dict:
        """The facts, but only if nothing has changed since they were locked."""
        if self.fingerprint != _fingerprint(self.pack_id, self.version, self.content):
            raise ValueError(f"{self.pack_id} version {self.version} was changed after locking")
        return json.loads(self.content)


def _fingerprint(pack_id: str, version: int, content: str) -> str:
    return hashlib.sha256(json.dumps([pack_id, version, content]).encode()).hexdigest()


def _plain(value):
    """Ordinary Python values, rounded so a tiny difference in a sum is not a new fact."""
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, dict):
        return {key: _plain(v) for key, v in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(v) for v in value]
    return round(value, 6) if isinstance(value, float) else value


def lock(pack_id: str, facts: dict, previous: LockedPack | None = None) -> LockedPack:
    """Version 1, or the next version if any fact changed, or `previous` if none did."""
    content = json.dumps(_plain(facts), sort_keys=True, ensure_ascii=False, allow_nan=False)
    version = 1
    if previous:
        if previous.pack_id != pack_id:
            raise ValueError(f"{previous.pack_id} is not an earlier version of {pack_id}")
        previous.read()  # refuse to build on a pack that was changed
        if previous.content == content:
            return previous
        version = previous.version + 1
    return LockedPack(pack_id, version, content, _fingerprint(pack_id, version, content))


def _shown(kind: str, number: float) -> str:
    if kind == AMOUNT:
        return f"{np.expm1(number):,.2f}"  # the model uses logs, so turn it back into money
    return f"{number:.1%}" if kind == SHARE else f"{round(number, 1):g}"


def reasons(result: Review, claim: str) -> list[dict]:
    """The inputs that raised this claim's score most, then the one that lowered it most."""
    pushes = result.pushes.loc[claim].sort_index().sort_values(ascending=False, kind="stable")
    up, down = pushes[pushes > 0][:REASONS_UP], pushes[pushes < 0][::-1][:REASONS_DOWN]
    found = []
    for name, push in pd.concat([up, down]).items():
        label, kind = INPUTS[name]
        if kind == WORD:
            words = result.claims.set_index("ClaimID")[name]
            value = words[claim]
            typical = (
                f"{(words[result.checked] == value).mean():.0%} of checked claims are the same"
            )
        elif kind == YES_NO:
            value = "yes" if result.inputs.loc[claim, name] else "no"
            typical = f"{result.inputs.loc[result.checked, name].mean():.0%} of checked claims do"
        else:
            value = _shown(kind, result.inputs.loc[claim, name])
            typical = _shown(kind, result.inputs.loc[result.checked, name].mean())
        effect = "raised the score" if push > 0 else "lowered the score"
        found.append(
            {
                "name": label,
                "value": value,
                "typical_checked_claim": typical,
                "effect": effect,
                "push": push,
            }
        )
    return found


def _numbered(letter: str, items: list[dict]) -> list[dict]:
    return [{"id": f"{letter}{n}", **item} for n, item in enumerate(items, start=1)]


def build(result: Review, claim: str) -> dict:
    """Every fact a report may use. Each has an ID. The claim's own answer is never included."""
    row = result.claims.set_index("ClaimID", drop=False).loc[claim]
    place = result.ranked.set_index("ClaimID").loc[claim]
    if not place["for_review"]:
        raise ValueError(f"{claim} is not on the review list")
    facts = [
        {"name": name, "value": None if pd.isna(row[column]) else row[column]}
        for name, column in CLAIM_FACTS.items()
    ]
    ranking = [
        {"name": "Place on the list", "value": place["rank"]},
        {"name": "Score from 0 to 1, used only to put claims in order", "value": place["score"]},
        {"name": "New claims ranked", "value": len(result.ranked)},
        {"name": "Claims sent for review", "value": result.ranked["for_review"].sum()},
    ]
    signals = []
    for key, (name, innocent) in SIGNALS.items():
        finding = result.signals[key][claim]
        signals.append(
            {
                "id": key,
                "name": name,
                "status": finding.status,
                "score": finding.score,
                "reason": finding.reason,
                "innocent_explanation": innocent,
                "evidence": finding.evidence,
            }
        )
    gaps = [
        {"text": f"{s['name']} could not be checked. {s['reason']}"}
        for s in signals
        if s["status"] == COULD_NOT_CHECK
    ]
    return {
        "claim": _numbered("C", facts),
        "ranking": _numbered("K", ranking),
        "reasons": _numbered("R", reasons(result, claim)),
        "signals": signals,
        "gaps": _numbered("G", gaps),
        "notes": _numbered("N", [{"text": text} for text in NOTES]),
        "source": {"dataset": result.dataset, "data_fingerprint": result.data_fingerprint},
    }


def lock_all(result: Review) -> list[LockedPack]:
    """Version 1 of the pack for every claim on the review list."""
    claims = result.ranked.loc[result.ranked["for_review"], "ClaimID"]
    return [lock(f"{result.dataset}/{claim}", build(result, claim)) for claim in claims]


def main() -> None:
    settings = load_settings()
    with connect_neo4j() as driver, driver.session() as session:
        s2 = read_s2(session, settings)
        for kind in ("network", "no_network"):
            packs = lock_all(review(session, kind, s2, settings))
            print(f"{kind}: {len(packs)} packs locked. Nothing was saved. The data is simulated.")
            if kind == "network":
                print(f"{packs[0].pack_id} version 1, fingerprint {packs[0].fingerprint}")
                print(json.dumps(packs[0].read(), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
