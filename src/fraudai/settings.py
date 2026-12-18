"""Reads config/settings.yaml and refuses settings that make no sense."""

from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    random_seed: int
    holdout_share: float
    cv_folds: int
    cv_repeats: int
    size_group_limits: tuple[int, ...]

    def __post_init__(self):
        # type() rather than isinstance(), because Python counts True as a whole number.
        for name, smallest in (("random_seed", 0), ("cv_folds", 2), ("cv_repeats", 1)):
            value = getattr(self, name)
            if type(value) is not int or value < smallest:
                raise ValueError(f"{name} must be a whole number, {smallest} or more")
        if type(self.holdout_share) is not float or not 0 < self.holdout_share < 1:
            raise ValueError("holdout_share must be a decimal between 0 and 1")
        limits = self.size_group_limits
        if type(limits) is not list or any(type(n) is not int or n < 1 for n in limits):
            raise ValueError("size_group_limits must be a list of whole numbers, 1 or more")
        if limits != sorted(set(limits)):
            raise ValueError("size_group_limits must go up, with no repeats")
        object.__setattr__(self, "size_group_limits", tuple(limits))  # so it cannot be edited


def load_settings(path: Path = ROOT / "config" / "settings.yaml") -> Settings:
    values = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(values, dict):
        # One error type for every bad setting keeps it simple for callers.
        raise ValueError(f"{path.name} must contain 'name: value' lines")  # noqa: TRY004
    expected = set(Settings.__dataclass_fields__)
    if set(values) != expected:
        wrong = sorted(map(str, set(values) ^ expected))
        raise ValueError(f"missing or unknown settings: {wrong}")
    return Settings(**values)
