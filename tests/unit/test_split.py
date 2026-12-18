import pandas as pd
import pytest

from fraudai.ranking.split import development_labels, folds, make_split, save_split
from fraudai.settings import Settings

SETTINGS = Settings(random_seed=42, holdout_share=0.2, cv_folds=5, cv_repeats=3)
# 200 invented providers, 1 in 10 labelled.
PROVIDERS = pd.Index([f"PRV{n:03}" for n in range(200)], name="Provider")
LABELS = pd.Series([n % 10 == 0 for n in range(200)], index=PROVIDERS, name="PotentialFraud")


@pytest.fixture
def folder(tmp_path):
    LABELS.map({True: "Yes", False: "No"}).to_csv(tmp_path / "Train-1.csv")
    return tmp_path


def test_split_sets_aside_a_fifth_with_the_same_label_balance():
    held_out = make_split(LABELS, SETTINGS) == "held_out"
    assert held_out.sum() == 40
    assert LABELS[held_out].sum() == 4
    assert LABELS[~held_out].sum() == 16


def test_same_seed_gives_the_same_split_whatever_the_file_order():
    shuffled = LABELS.sample(frac=1, random_state=1)
    assert make_split(LABELS, SETTINGS).equals(make_split(shuffled, SETTINGS))


def test_split_cannot_be_replaced_by_a_different_one(folder):
    save_split(folder, SETTINGS)
    before = (folder / "split.csv").read_bytes()
    save_split(folder, SETTINGS)  # the same split again is fine
    other = Settings(random_seed=43, holdout_share=0.2, cv_folds=5, cv_repeats=3)
    with pytest.raises(RuntimeError):
        save_split(folder, other)
    assert (folder / "split.csv").read_bytes() == before


def test_held_out_providers_never_get_past_development_labels(folder):
    group = save_split(folder, SETTINGS)
    labels = development_labels(folder)
    assert set(labels.index) == set(group.index[group == "development"])
    assert labels.equals(LABELS[labels.index])


def test_saved_split_file_does_not_contain_the_answers(folder):
    save_split(folder, SETTINGS)
    assert list(pd.read_csv(folder / "split.csv").columns) == ["Provider", "group"]


def test_folds_never_share_a_provider_and_test_everyone_once_per_repeat():
    pairs = folds(LABELS, SETTINGS)
    assert len(pairs) == 15
    for train, test in pairs:
        assert train.intersection(test).empty
        assert LABELS[test].sum() == 4  # same balance in every practice test
    for start in (0, 5, 10):
        tested = [provider for _, test in pairs[start : start + 5] for provider in test]
        assert sorted(tested) == list(PROVIDERS)


def test_folds_repeat_exactly():
    first, second = folds(LABELS, SETTINGS), folds(LABELS.iloc[::-1], SETTINGS)
    assert all(a[1].equals(b[1]) for a, b in zip(first, second, strict=True))


def test_running_the_split_reveals_only_group_sizes(folder, capsys, monkeypatch):
    from fraudai.ranking import split

    monkeypatch.setattr(split, "save_split", lambda: make_split(LABELS, SETTINGS))
    split.main()
    assert capsys.readouterr().out == "development: 160 providers\nheld_out: 40 providers\n"


@pytest.mark.parametrize("rows", ["A,Yes\nA,No", "A,Yes\nB,Maybe", "A,Yes\nB,", ",Yes\nB,No"])
def test_bad_label_files_are_refused(tmp_path, rows):
    (tmp_path / "Train-1.csv").write_text(f"Provider,PotentialFraud\n{rows}\n", encoding="utf-8")
    with pytest.raises(ValueError):
        save_split(tmp_path, SETTINGS)
