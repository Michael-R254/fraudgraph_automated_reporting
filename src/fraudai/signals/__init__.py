"""Warning signs. Each gives a score, its evidence and a plain reason."""

from dataclasses import dataclass

FLAGGED = "flagged"
NOTHING_FOUND = "nothing found"
COULD_NOT_CHECK = "could not check"


@dataclass(frozen=True)
class Finding:
    status: str  # one of the three above
    score: float | None  # None when it could not be checked, never zero
    reason: str
    evidence: dict
