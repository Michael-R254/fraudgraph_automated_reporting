"""Needs Postgres running. Works in a throwaway schema, so no permanent record is touched."""

import threading
import uuid

import psycopg
import pytest

from fraudai.audit.decisions import ALREADY_RECORDED, RECORDED, history, record
from fraudai.audit.store import apply_schema
from fraudai.db import connect_postgres


@pytest.fixture
def schema():
    """A private copy of the tables with one run that lists one claim. Dropped afterwards."""
    name = f"test_{uuid.uuid4().hex}"
    with connect_postgres() as setup:
        setup.execute(f"CREATE SCHEMA {name}")
        setup.execute(f"SET search_path TO {name}")
        apply_schema(setup)
        setup.execute(
            "INSERT INTO runs (dataset, data_fingerprint, answers_fingerprint, settings,"
            " code_version, unsaved_code) VALUES ('x', 'a', 'b', '{}', 'c', false)"
        )
        setup.execute("INSERT INTO packs VALUES ('x/A1', 1, '{}', 'f')")
        setup.execute("INSERT INTO run_packs VALUES (1, 'x/A1', 1)")
        setup.commit()
    yield name
    with connect_postgres() as cleanup:
        cleanup.execute(f"DROP SCHEMA {name} CASCADE")


def connect(schema):
    connection = connect_postgres()
    connection.execute(f"SET search_path TO {schema}")
    connection.commit()
    return connection


def test_repeats_are_stored_once_but_a_change_of_mind_is_kept(schema):
    with connect(schema) as connection:
        assert record(connection, 1, "x/A1", "confirm", "AB", "Links.") == (RECORDED, 1)
        assert record(connection, 1, "x/A1", "confirm", "AB", "Links.") == (ALREADY_RECORDED, 1)
        assert record(connection, 1, "x/A1", "dismiss", "AB", "Links.")[0] == RECORDED
        # Going back to the first decision is a new decision, not a repeat.
        assert record(connection, 1, "x/A1", "confirm", "AB", "Links.")[0] == RECORDED
        made = history(connection, 1, "x/A1")
        assert [d["decision"] for d in made] == ["confirm", "dismiss", "confirm"]
        assert made[-1]["made"].endswith(" UTC")


def test_only_a_claim_the_run_listed_can_be_decided(schema):
    with connect(schema) as connection:
        for run_id, pack_id in ((1, "x/B2"), (2, "x/A1")):
            with pytest.raises(LookupError):
                record(connection, run_id, pack_id, "confirm", "AB", "Links.")
        assert history(connection, 1, "x/A1") == []


@pytest.mark.parametrize(
    ("decision", "reviewer", "note"),
    [
        ("fraudulent", "AB", "x"),
        ("confirm", "ab", "x"),
        ("confirm", "AB", ""),
        ("confirm", "AB", "x" * 501),
    ],
)
def test_the_database_refuses_bad_values_even_without_the_api(schema, decision, reviewer, note):
    with connect(schema) as connection, pytest.raises(psycopg.errors.CheckViolation):
        record(connection, 1, "x/A1", decision, reviewer, note)


@pytest.mark.parametrize("change", ["DELETE FROM decisions", "UPDATE decisions SET note = 'x'"])
def test_a_decision_cannot_be_changed_or_deleted(schema, change):
    with connect(schema) as connection:
        record(connection, 1, "x/A1", "confirm", "AB", "Links.")
        with pytest.raises(psycopg.errors.RaiseException, match="permanent record"):
            connection.execute(change)


def test_two_identical_requests_at_the_same_moment_are_stored_once(schema):
    start = threading.Barrier(8)
    results = []

    def send():
        with connect(schema) as connection:
            start.wait()
            results.append(record(connection, 1, "x/A1", "confirm", "AB", "Links.")[0])

    threads = [threading.Thread(target=send) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(results) == [ALREADY_RECORDED] * 7 + [RECORDED]
    with connect(schema) as connection:
        assert len(history(connection, 1, "x/A1")) == 1
