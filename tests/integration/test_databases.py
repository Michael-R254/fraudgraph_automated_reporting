"""Needs the databases running: docker compose up -d --wait"""

import neo4j
import psycopg
import pytest

from fraudai.db import connect_neo4j, connect_postgres


def test_neo4j_answers():
    with connect_neo4j() as driver:
        records, _, _ = driver.execute_query("RETURN 1 AS answer")
    assert records[0]["answer"] == 1


def test_postgres_answers():
    with connect_postgres() as connection:
        assert connection.execute("SELECT 1").fetchone() == (1,)


def test_neo4j_refuses_a_wrong_password():
    with connect_neo4j("not-the-password") as driver, pytest.raises(neo4j.exceptions.AuthError):
        driver.verify_connectivity()


def test_postgres_refuses_a_wrong_password():
    with pytest.raises(psycopg.OperationalError, match="password authentication failed"):
        connect_postgres("not-the-password")
