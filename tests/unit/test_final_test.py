"""The final pair is opened once, from saved code, and only by ranking/final_test.py."""

import re

import pytest

from fraudai.ingest.load import MOTOR
from fraudai.ranking import final_test
from fraudai.settings import ROOT, load_settings

SETTINGS = load_settings()


@pytest.fixture
def sealed(tmp_path, monkeypatch):
    """No unsaved changes, no earlier result, and a comparison that must not be reached."""
    reached = []

    def compare(*arguments, **options):
        reached.append(options)
        raise RuntimeError("stopped part-way")

    monkeypatch.setattr(final_test, "RESULT", tmp_path / "final_test.csv")
    monkeypatch.setattr(final_test, "unsaved_changes", lambda: "")
    monkeypatch.setattr(final_test, "code_version", lambda: "c" * 40)
    monkeypatch.setattr(final_test, "check", lambda driver, settings: None)
    monkeypatch.setattr(final_test, "compare", compare)
    return reached


class FakeDriver:
    def session(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def test_unsaved_changes_stop_it_before_anything_is_opened(sealed, monkeypatch):
    monkeypatch.setattr(final_test, "unsaved_changes", lambda: " M src/x.py")
    with pytest.raises(SystemExit, match="Save every change"):
        final_test.run(FakeDriver(), SETTINGS)
    assert not final_test.RESULT.exists()
    assert sealed == []


def test_the_record_is_made_before_the_answers_so_a_failed_run_still_counts(sealed):
    with pytest.raises(RuntimeError, match="part-way"):
        final_test.run(FakeDriver(), SETTINGS)
    assert sealed == [{"final": True}]
    first_line = final_test.RESULT.read_text(encoding="utf-8").splitlines()[0]
    assert first_line.startswith(f"# Final pair, seed {SETTINGS.final_seed}. Commit {'c' * 40}.")


def test_it_can_never_run_a_second_time(sealed):
    final_test.RESULT.write_text("# earlier\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="opened before"):
        final_test.run(FakeDriver(), SETTINGS)
    assert sealed == []
    assert final_test.RESULT.read_text(encoding="utf-8") == "# earlier\n"


def test_only_the_final_test_asks_for_the_final_answers():
    asking = [
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "src").rglob("*.py")
        if re.search(r"final\s*=\s*True", path.read_text(encoding="utf-8"))
    ]
    assert asking == ["src/fraudai/ranking/final_test.py"]


def test_it_uses_its_own_graph_and_the_spec_counts():
    assert final_test.PORT != 7687
    assert final_test.SPEC == {"claims": 7364, "links": 31166}


@pytest.mark.skipif(not MOTOR.exists(), reason="run simulator/make_data.py first")
def test_the_pair_check_passes_the_development_pair_and_catches_a_real_difference():
    network = final_test.load(f"{SETTINGS.development_seed}_network")
    no_network = final_test.load(f"{SETTINGS.development_seed}_no_network")
    assert final_test.same_claims_and_links(network, no_network)  # only file names differ
    moved = no_network.links.copy()
    moved.loc[0, "party"] = "Garage 999"
    assert not final_test.same_claims_and_links(network, no_network._replace(links=moved))
    fewer = no_network._replace(claims=no_network.claims.iloc[1:])
    assert not final_test.same_claims_and_links(network, fewer)
