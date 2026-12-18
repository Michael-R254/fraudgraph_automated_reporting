"""Needs Neo4j running. Every test undoes its own changes, so a loaded graph is left alone."""

import pytest
from neo4j.exceptions import ConstraintError

from fraudai.db import connect_neo4j
from fraudai.graph.load import apply_constraints

LABELS = ["Claim", "Policyholder", "Garage", "Broker", "Person"]
TEST_ID = "only-used-by-tests"


@pytest.fixture(scope="module")
def driver():
    with connect_neo4j() as driver:
        apply_constraints(driver)
        yield driver


@pytest.fixture
def undone(driver):
    """A transaction that is always rolled back."""
    with driver.session() as session, session.begin_transaction() as transaction:
        yield transaction
        transaction.rollback()


def rules(driver):
    records, _, _ = driver.execute_query(
        "SHOW CONSTRAINTS YIELD name, type, labelsOrTypes, properties ORDER BY name"
    )
    return [record.data() for record in records]


def test_every_node_type_has_a_rule_and_applying_twice_changes_nothing(driver):
    before = rules(driver)
    assert sorted(r["labelsOrTypes"][0] for r in before) == sorted(LABELS)
    assert all(r["type"] == "UNIQUENESS" and r["properties"] == ["id"] for r in before)
    apply_constraints(driver)
    assert rules(driver) == before


@pytest.mark.parametrize("label", LABELS)
def test_a_duplicate_id_is_refused(undone, label):
    # A label cannot be a query parameter, but these come from the fixed list above.
    create = f"CREATE (:{label} {{id: $id}})"
    undone.run(create, id=TEST_ID).consume()
    with pytest.raises(ConstraintError):
        undone.run(create, id=TEST_ID).consume()


def test_different_kinds_of_node_may_share_an_id(undone):
    for label in LABELS:
        undone.run(f"CREATE (:{label} {{id: $id}})", id=TEST_ID).consume()
    found = undone.run("MATCH (n {id: $id}) RETURN count(n) AS n", id=TEST_ID).single()["n"]
    assert found == len(LABELS)
