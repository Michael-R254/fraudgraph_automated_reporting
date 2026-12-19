"""Reads config/settings.yaml and refuses settings that make no sense."""

from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    random_seed: int
    development_seed: int
    final_seed: int
    cv_folds: int
    cv_repeats: int
    s1_times_usual: int
    s2_times_more: int
    s2_times_fewer: float
    s2_fewest_similar: int

    def __post_init__(self):
        # type() rather than isinstance(), because Python counts True as a whole number.
        for name, smallest in (
            ("random_seed", 0),
            ("development_seed", 0),
            ("final_seed", 0),
            ("cv_folds", 2),
            ("cv_repeats", 1),
            ("s1_times_usual", 1),
            ("s2_times_more", 1),
            ("s2_fewest_similar", 1),
        ):
            value = getattr(self, name)
            if type(value) is not int or value < smallest:
                raise ValueError(f"{name} must be a whole number, {smallest} or more")
        fewer = self.s2_times_fewer
        if type(fewer) not in (int, float) or not 1 < fewer < float("inf"):
            raise ValueError("s2_times_fewer must be a number above 1")
        if self.development_seed == self.final_seed:
            raise ValueError("the final pair must not be the development pair")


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
