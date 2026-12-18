"""Needs Neo4j running. Every test undoes its own changes, so a loaded graph is left alone."""

import pandas as pd
import pytest
from neo4j.exceptions import ConstraintError

from fraudai.db import connect_neo4j
from fraudai.graph.load import apply_constraints, refuse_other_loads, write
from fraudai.ingest.load import Loaded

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


def small_load():
    """T1 and T2 share a garage and a policyholder. Only T1 has a broker and another person."""
    claims = pd.DataFrame({"ClaimID": ["T1", "T2"], "Police": ["Yes", "No"]}).assign(
        ContractID="T", ClaimAmountOrig=100.0, ClaimDate=1.5, ValueCar=900.0, source_file="claims"
    )
    links = pd.DataFrame(
        [
            *[("T1", "Garage", "TG"), ("T2", "Garage", "TG")],
            *[("T1", "Policyholder", "TH"), ("T2", "Policyholder", "TH")],
            *[("T1", "Broker", "TB"), ("T1", "Person", "TP")],
        ],
        columns=["ClaimID", "party_type", "party"],
    ).assign(source_file="links")
    return Loaded(claims, links, None, {})


def contents(transaction):
    nodes = transaction.run(
        "MATCH (n {load_id: $id}) RETURN labels(n)[0] AS kind, n.id AS id, n.source_file AS file",
        id=TEST_ID,
    ).values()
    links = transaction.run(
        "MATCH (a)-[r {load_id: $id}]->(b) RETURN a.id, type(r), b.id, r.source_file", id=TEST_ID
    ).values()
    return sorted(nodes), sorted(links)


def test_a_small_load_matches_a_hand_worked_example_and_loading_twice_changes_nothing(undone):
    write(undone, small_load(), TEST_ID)
    nodes, links = contents(undone)
    assert nodes == [
        ["Broker", "TB", "links"],
        ["Claim", "T1", "claims"],
        ["Claim", "T2", "claims"],
        ["Garage", "TG", "links"],
        ["Person", "TP", "links"],
        ["Policyholder", "TH", "links"],
    ]
    assert links == [
        ["T1", "ARRANGED_BY", "TB", "links"],
        ["T1", "INVOLVES", "TP", "links"],
        ["T1", "REPAIRED_AT", "TG", "links"],
        ["T2", "REPAIRED_AT", "TG", "links"],
        ["TH", "MADE", "T1", "links"],
        ["TH", "MADE", "T2", "links"],
    ]
    write(undone, small_load(), TEST_ID)
    assert contents(undone) == (nodes, links)


def test_different_data_is_refused(undone):
    undone.run("CREATE (:Claim {id: $id, load_id: 'another load'})", id=TEST_ID).consume()
    with pytest.raises(RuntimeError, match="from other data"):
        refuse_other_loads(undone, TEST_ID)
