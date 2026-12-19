import pytest
import yaml

from fraudai.settings import load_settings

GOOD = {
    "random_seed": 42,
    "development_seed": 1,
    "final_seed": 2,
    "cv_folds": 5,
    "cv_repeats": 10,
    "s1_times_usual": 3,
    "s2_times_more": 3,
    "s2_times_fewer": 1.5,
    "s2_fewest_similar": 30,
    "s3_years": 1,
    "s4_share_of_value": 0.5,
    "review_share": 0.1,
}


def test_project_settings_load():
    settings = load_settings()
    assert (settings.cv_folds, settings.cv_repeats) == (5, 10)  # the stage 2 decision rule
    assert (settings.development_seed, settings.final_seed) == (46, 49)  # SPEC.md


def test_good_settings_are_accepted(tmp_path):
    path = tmp_path / "settings.yaml"
    path.write_text(yaml.safe_dump(GOOD), encoding="utf-8")
    assert load_settings(path).random_seed == 42


@pytest.mark.parametrize(
    "values",
    [
        GOOD | {"final_seed": 1},  # the sealed pair would be the practice pair
        GOOD | {"random_seed": "many"},  # not a number
        GOOD | {"random_seed": True},  # yes/no instead of a number
        GOOD | {"cv_folds": 1},  # nothing left to test on
        GOOD | {"cv_repeats": 0},  # no tests at all
        GOOD | {"s2_times_fewer": 1},  # would flag a usual claim
        GOOD | {"s4_share_of_value": 0},  # would flag every claim
        {"random_seed": 42},  # some are missing
        GOOD | {"final_sed": 3},  # misspelt extra
        None,  # empty file
    ],
)
def test_bad_settings_are_refused(tmp_path, values):
    path = tmp_path / "settings.yaml"
    path.write_text(yaml.safe_dump(values), encoding="utf-8")
    with pytest.raises(ValueError):
        load_settings(path)
