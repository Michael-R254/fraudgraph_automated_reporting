"""Compares everything in the graph with the files, and lists every difference.

Run it:  uv run python -m fraudai.graph.checks
"""

import neo4j

from fraudai.db import connect_neo4j
from fraudai.graph.load import CLAIM_PROPERTIES, development_data
from fraudai.ingest.load import Loaded

RELATIONSHIPS = {"Garage": "REPAIRED_AT", "Broker": "ARRANGED_BY", "Person": "INVOLVES"}


def expected(data: Loaded, load_id: str) -> dict[tuple, dict]:
    """What the files say should be there: (kind, id) or (from, type, to), and its details."""
    things = {}
    for row in data.claims[[*CLAIM_PROPERTIES, "source_file"]].to_dict("records"):
        claim = row.pop("ClaimID")
        things["Claim", claim] = row | {"id": claim, "load_id": load_id}
    for row in data.links.to_dict("records"):
        claim, kind, party = row["ClaimID"], row["party_type"], row["party"]
        stamp = {"source_file": row["source_file"], "load_id": load_id}
        things[kind, party] = stamp | {"id": party}
        if kind == "Policyholder":
            things[party, "MADE", claim] = stamp
        else:
            things[claim, RELATIONSHIPS[kind], party] = stamp
    return things


def read_graph(transaction: neo4j.Transaction) -> list[tuple[tuple, dict]]:
    """Every node and relationship, with all its details."""
    nodes = transaction.run("MATCH (n) RETURN labels(n) AS labels, n.id AS id, properties(n) AS p")
    found = [((*r["labels"], r["id"]), r["p"]) for r in nodes]
    links = transaction.run(
        "MATCH (a)-[r]->(b) RETURN a.id AS a, type(r) AS type, b.id AS b, properties(r) AS p"
    )
    return found + [((r["a"], r["type"], r["b"]), r["p"]) for r in links]


def compare(wanted: dict[tuple, dict], found: list[tuple[tuple, dict]]) -> list[str]:
    """Every difference in plain words. An empty list means the graph matches the files."""
    problems, seen = [], set()
    for key, details in found:
        name = " ".join(map(str, key))
        if key in seen:
            problems.append(f"there twice: {name}")
        elif key not in wanted:
            problems.append(f"not in the files: {name}")
        elif details != wanted[key]:
            fields = sorted(
                field
                for field in details.keys() | wanted[key].keys()
                if details.get(field) != wanted[key].get(field)
            )
            problems.append(f"details differ: {name} ({', '.join(fields)})")
        seen.add(key)
    return problems + [f"missing: {' '.join(key)}" for key in wanted if key not in seen]


def main() -> None:
    wanted = expected(*development_data())
    with connect_neo4j() as driver, driver.session() as session:
        found = session.execute_read(read_graph)
    problems = compare(wanted, found)
    for problem in problems[:20]:
        print(problem)
    if problems:
        raise SystemExit(f"FAILED: {len(problems):,} differences between the graph and the files")
    print(f"PASSED: all {len(found):,} nodes and relationships match the files")


if __name__ == "__main__":
    main()
