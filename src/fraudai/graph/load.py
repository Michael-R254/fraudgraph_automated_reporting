"""Loads the development claims and links into Neo4j. Running it again changes nothing.

Run it:  uv run python -m fraudai.graph.load
"""

import hashlib

import neo4j

from fraudai.db import connect_neo4j
from fraudai.ingest.load import MOTOR, Loaded, load
from fraudai.settings import ROOT, load_settings

CYPHER = ROOT / "cypher"
CLAIM_PROPERTIES = ["ClaimID", "ContractID", "ClaimAmountOrig", "ClaimDate", "ValueCar", "Police"]
LINK_FILES = {
    "Garage": "load_garages.cypher",
    "Broker": "load_brokers.cypher",
    "Person": "load_persons.cypher",
    "Policyholder": "load_policyholders.cypher",
}


def read_cypher(name: str) -> str:
    return (CYPHER / name).read_text(encoding="utf-8")


def apply_constraints(driver: neo4j.Driver) -> None:
    """Make Neo4j refuse a second node with the same ID. Safe to run again."""
    for statement in read_cypher("constraints.cypher").split(";"):
        if statement.strip():
            driver.execute_query(statement)


def refuse_other_loads(transaction: neo4j.Transaction, load_id: str) -> None:
    """The two pairs reuse claim IDs, so mixing them would join unrelated claims."""
    query = "MATCH (n) WHERE n.load_id IS NULL OR n.load_id <> $load_id RETURN count(n) AS others"
    others = transaction.run(query, load_id=load_id).single()["others"]
    if others:
        raise RuntimeError(f"the graph holds {others:,} nodes from other data. Nothing was loaded")


def write(transaction: neo4j.Transaction, data: Loaded, load_id: str) -> None:
    """Add the claims, then everything linked to them."""

    def run(name, frame, columns):
        for source_file, rows in frame.groupby("source_file"):
            transaction.run(
                read_cypher(name),
                rows=rows[columns].to_dict("records"),
                source_file=source_file,
                load_id=load_id,
            ).consume()

    run("load_claims.cypher", data.claims, CLAIM_PROPERTIES)
    for kind, name in LINK_FILES.items():
        run(name, data.links[data.links["party_type"] == kind], ["ClaimID", "party"])


def fingerprint(data: Loaded) -> str:
    """Always the same for the same two files."""
    files = b"".join((MOTOR / name).read_bytes() for name in data.rows_read)
    return hashlib.sha256(files).hexdigest()[:12]


def development_data() -> tuple[Loaded, str]:
    """The claims and links, and a load_id that is always the same for the same files."""
    # Both datasets in a pair have the same claims and links, so one graph serves both.
    data = load(f"{load_settings().development_seed}_network")
    return data, fingerprint(data)


def load_graph(driver: neo4j.Driver, data: Loaded, load_id: str) -> None:
    """Load one pair's claims and links, unless the graph holds other data."""

    def check_then_write(transaction):
        refuse_other_loads(transaction, load_id)
        write(transaction, data, load_id)

    apply_constraints(driver)
    with driver.session() as session:
        # One transaction, so a failure part-way leaves nothing half loaded.
        session.execute_write(check_then_write)


def main() -> None:
    data, load_id = development_data()
    with connect_neo4j() as driver:
        load_graph(driver, data, load_id)
        nodes = "MATCH (n) RETURN labels(n)[0] AS kind, count(n) AS total ORDER BY kind"
        links = "MATCH ()-[r]->() RETURN type(r) AS kind, count(r) AS total ORDER BY kind"
        print(f"Load {load_id}, from {', '.join(data.rows_read)}. The data is simulated.")
        for query in (nodes, links):
            for record in driver.execute_query(query).records:
                print(f"  {record['kind']}: {record['total']:,}")


if __name__ == "__main__":
    main()
