"""Needs both databases running. Every test undoes its own changes."""

import subprocess

import psycopg
import pytest

from fraudai.audit import store
from fraudai.audit.store import apply_schema, code_differs, read_pack, rebuild, save_run
from fraudai.db import connect_neo4j, connect_postgres
from fraudai.ingest.load import MOTOR
from fraudai.ranking.split import answers_fingerprint
from fraudai.settings import load_settings
from fraudai.signals import FLAGGED, Finding

needs_data = pytest.mark.skipif(not MOTOR.exists(), reason="run simulator/make_data.py first")


@pytest.fixture
def connection():
    """A Postgres connection that is always rolled back."""
    with connect_postgres() as connection:
        apply_schema(connection)
        yield connection
        connection.rollback()


@pytest.fixture(scope="module")
def session():
    with connect_neo4j() as driver, driver.session() as session:
        yield session


@pytest.fixture(scope="module")
def real(session):
    settings = load_settings()
    answers = answers_fingerprint(settings.development_seed, "network", settings)
    return store.make_review(session, "network", settings), settings, answers


@pytest.mark.parametrize("table", ["runs", "packs", "run_packs"])
@pytest.mark.parametrize("change", ["DELETE FROM {}", "TRUNCATE {} CASCADE", "UPDATE {} SET {}"])
def test_saved_rows_cannot_be_changed(connection, table, change):
    column = "dataset = 'x'" if table == "runs" else "version = 9"
    with pytest.raises(psycopg.errors.RaiseException, match="permanent record"):
        connection.execute(change.format(table, column))


def test_code_changes_are_noticed(tmp_path):
    def git(*arguments):
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *arguments],
            cwd=tmp_path,
            check=True,
            capture_output=True,
        )

    for name in ("src/a.py", "cypher/a.cypher", "uv.lock", "notes.md"):
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_text("1\n")
    git("init")
    git("add", ".")
    git("commit", "-m", "first")
    commit = store.code_version(tmp_path)
    assert not code_differs(commit, tmp_path)

    (tmp_path / "notes.md").write_text("2\n")
    git("commit", "-am", "only notes")
    assert not code_differs(commit, tmp_path)  # a new commit, but the same code

    reports = tmp_path / "src/fraudai/reports"
    reports.mkdir(parents=True)
    (reports / "page.py").write_text("new\n")
    assert not code_differs(commit, tmp_path)  # reports cannot change a pack
    for name in ("src/fraudai/api/main.py", "src/fraudai/audit/decisions.py"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("new\n")
    assert not code_differs(commit, tmp_path)  # nor can the API or decisions
    (tmp_path / "src/fraudai/audit/store.py").write_text("new\n")
    assert code_differs(commit, tmp_path)  # but the rest of audit can
    (tmp_path / "src/fraudai/audit/store.py").unlink()

    (tmp_path / "src/b.py").write_text("new\n")
    assert code_differs(commit, tmp_path)  # a new file Git does not know about
    (tmp_path / "src/b.py").unlink()
    (tmp_path / "src/a.py").write_text("2\n")
    assert code_differs(commit, tmp_path)
    assert code_differs("0" * 40, tmp_path)  # an unknown commit is never called the same


@needs_data
def test_a_stored_pack_is_rebuilt_exactly(connection, session, real, monkeypatch):
    run = save_run(connection, *real, "c" * 40, False)
    claim = real[0].ranked["ClaimID"][0]
    pack_id = f"46_network/{claim}"

    monkeypatch.setattr(store, "code_differs", lambda commit: False)
    assert rebuild(connection, session, run, pack_id)[0] == "same"

    monkeypatch.setattr(store, "code_differs", lambda commit: True)
    status, reason = rebuild(connection, session, run, pack_id)
    assert (status, "code has changed" in reason) == ("could not check", True)

    with pytest.raises(LookupError):
        read_pack(connection, run, "46_network/nobody")


@needs_data
def test_changed_code_data_answers_or_seed_is_could_not_check(
    connection, session, real, monkeypatch
):
    monkeypatch.setattr(store, "code_differs", lambda commit: False)
    result, settings, answers = real
    pack_id = f"46_network/{result.ranked['ClaimID'][0]}"
    sealed = type(settings)(**{**store.asdict(settings), "development_seed": 49, "final_seed": 46})
    for arguments, text in (
        ((result, settings, answers, "c", True), "never saved in Git"),
        ((result, settings, "other", "c", False), "answers file"),
        ((result._replace(data_fingerprint="x"), settings, answers, "c", False), "links file"),
        ((result, sealed, answers, "c", False), "different development pair"),
    ):
        run = save_run(connection, *arguments)
        status, reason = rebuild(connection, session, run, pack_id)
        assert (status, text in reason) == ("could not check", True), reason


@needs_data
def test_a_second_run_saves_only_what_changed(connection, session, real, monkeypatch):
    def count():
        return connection.execute("SELECT count(*) FROM packs").fetchone()[0]

    result, *rest = real
    first = save_run(connection, result, *rest, "c", False)
    before = count()
    second = save_run(connection, result, *rest, "c", False)
    assert (second > first, count()) == (True, before)

    claim = result.ranked["ClaimID"][0]
    pack_id = f"46_network/{claim}"
    old = read_pack(connection, first, pack_id)
    s3 = result.signals["S3"] | {claim: Finding(FLAGGED, 1.0, "Changed.", {"earlier": []})}
    changed = result._replace(signals=result.signals | {"S3": s3})
    third = save_run(connection, changed, *rest, "c", False)
    assert count() == before + 1
    assert read_pack(connection, third, pack_id).version == old.version + 1
    assert read_pack(connection, first, pack_id) == old  # version 1 is left alone

    monkeypatch.setattr(store, "code_differs", lambda commit: False)
    assert rebuild(connection, session, third, pack_id)[0] == "different"
    assert rebuild(connection, session, first, pack_id)[0] == "same"


@needs_data
def test_a_failure_part_way_saves_nothing(connection, real, monkeypatch):
    def fail(*arguments):
        raise OSError

    before = connection.execute("SELECT count(*) FROM runs").fetchone()
    monkeypatch.setattr(store, "lock", fail)
    with pytest.raises(OSError):
        save_run(connection, *real, "c", False)
    assert connection.execute("SELECT count(*) FROM runs").fetchone() == before
