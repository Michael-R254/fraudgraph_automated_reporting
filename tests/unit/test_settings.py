import pytest

from fraudai.settings import load_settings


def test_project_settings_load():
    settings = load_settings()
    assert settings.holdout_share == 0.2  # CLAUDE.md: set aside 20% of providers
    assert settings.random_seed == 42


@pytest.mark.parametrize(
    "text",
    [
        "random_seed: 42\nholdout_share: 1.5",  # share is too big
        "random_seed: 42\nholdout_share: 0.0",  # nothing would be set aside
        "random_seed: many\nholdout_share: 0.2",  # not a number
        "random_seed: true\nholdout_share: 0.2",  # yes/no instead of a number
        "random_seed: 42",  # one is missing
        "random_seed: 42\nholdout_share: 0.2\nholdout_shar: 0.3",  # misspelt extra
        "",  # empty file
    ],
)
def test_bad_settings_are_refused(tmp_path, text):
    path = tmp_path / "settings.yaml"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError):
        load_settings(path)
