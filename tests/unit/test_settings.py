import pytest
import yaml

from fraudai.settings import load_settings

GOOD = {"random_seed": 42, "holdout_share": 0.2, "cv_folds": 5, "cv_repeats": 10}
GOOD["size_group_limits"] = [20, 50]


def test_project_settings_load():
    settings = load_settings()
    assert settings.holdout_share == 0.2  # CLAUDE.md: set aside 20% of providers
    assert (settings.cv_folds, settings.cv_repeats) == (5, 10)  # the stage 2 decision rule


def test_good_settings_are_accepted(tmp_path):
    path = tmp_path / "settings.yaml"
    path.write_text(yaml.safe_dump(GOOD), encoding="utf-8")
    assert load_settings(path).random_seed == 42


@pytest.mark.parametrize(
    "values",
    [
        GOOD | {"holdout_share": 1.5},  # share is too big
        GOOD | {"holdout_share": 0.0},  # nothing would be set aside
        GOOD | {"random_seed": "many"},  # not a number
        GOOD | {"random_seed": True},  # yes/no instead of a number
        GOOD | {"cv_folds": 1},  # nothing left to test on
        GOOD | {"cv_repeats": 0},  # no tests at all
        GOOD | {"size_group_limits": [50, 20]},  # going down
        GOOD | {"size_group_limits": 20},  # not a list
        {"random_seed": 42},  # some are missing
        GOOD | {"holdout_shar": 0.3},  # misspelt extra
        None,  # empty file
    ],
)
def test_bad_settings_are_refused(tmp_path, values):
    path = tmp_path / "settings.yaml"
    path.write_text(yaml.safe_dump(values), encoding="utf-8")
    with pytest.raises(ValueError):
        load_settings(path)
