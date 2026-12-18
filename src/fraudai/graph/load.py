"""Prepares the Neo4j graph. Loading the claims and links is added in task 3.2."""

import neo4j

from fraudai.settings import ROOT

CYPHER = ROOT / "cypher"


def apply_constraints(driver: neo4j.Driver) -> None:
    """Make Neo4j refuse a second node with the same ID. Safe to run again."""
    text = (CYPHER / "constraints.cypher").read_text(encoding="utf-8")
    for statement in text.split(";"):
        if statement.strip():
            driver.execute_query(statement)
