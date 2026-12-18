"""Needs Neo4j running. Every test undoes its own changes, so a loaded graph is left alone."""

import pandas as pd
import pytest
from neo4j.exceptions import ConstraintError

from fraudai.db import connect_neo4j
from fraudai.graph.checks import compare, expected, read_graph
from fraudai.graph.load import apply_constraints, development_data, refuse_other_loads, write
from fraudai.ingest.load import MOTOR, Loaded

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


def test_the_checker_accepts_a_good_load_and_names_every_planted_fault(undone):
    wanted = expected(small_load(), TEST_ID)
    write(undone, small_load(), TEST_ID)

    def problems():
        # Only this test's nodes and relationships, because the real graph may be loaded too.
        found = [(key, p) for key, p in read_graph(undone) if p.get("load_id") == TEST_ID]
        return sorted(compare(wanted, found))

    assert problems() == []
    for fault in (
        "MATCH (:Claim {id: 'T1'})-[r:INVOLVES]->() DELETE r",
        "MATCH (c:Claim {id: 'T1'}) SET c.answer = true",  # a column that should not be there
    ):
        undone.run(fault).consume()
    undone.run(
        "MATCH (c:Claim {id: 'T2'}), (h:Policyholder {id: 'TH'}) "
        "CREATE (c)-[:ARRANGED_BY {load_id: $id}]->(:Broker {id: 'Missing', load_id: $id}) "
        "CREATE (h)-[:MADE {load_id: $id, source_file: 'links'}]->(c)",
        id=TEST_ID,
    ).consume()
    assert problems() == [
        "details differ: Claim T1 (answer)",
        "missing: T1 INVOLVES TP",
        "not in the files: Broker Missing",
        "not in the files: T2 ARRANGED_BY Missing",
        "there twice: TH MADE T2",
    ]


# The data is not in Git, so this only runs on a computer that has made it.
@pytest.mark.skipif(not MOTOR.exists(), reason="run simulator/make_data.py first")
def test_the_real_graph_matches_the_files_and_loading_again_changes_nothing(undone):
    data, load_id = development_data()
    wanted = expected(data, load_id)
    before = read_graph(undone)
    if before:  # already loaded, so check it as it stands
        assert compare(wanted, before) == []
    refuse_other_loads(undone, load_id)
    write(undone, data, load_id)
    after = read_graph(undone)
    assert len(after) == 20_996 + 31_010
    assert compare(wanted, after) == []
