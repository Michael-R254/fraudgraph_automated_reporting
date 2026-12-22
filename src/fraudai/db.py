"""Opens connections to the two databases. Passwords come from .env and are never printed."""

import os

import neo4j
import psycopg

from fraudai.settings import ROOT


def _password(name: str) -> str:
    """Use a real environment variable if there is one, otherwise read .env."""
    if value := os.environ.get(name):
        return value
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8-sig").splitlines():
            key, _, value = line.partition("=")
            if key.strip() == name and value.strip():
                return value.strip()
    raise RuntimeError(f"{name} is not set. Copy .env.example to .env and fill it in.")


def connect_neo4j(password: str | None = None, port: int = 7687) -> neo4j.Driver:
    """Port 7687 is the development graph. 7688 is the final pair's, for task 8.2 only."""
    auth = ("neo4j", password or _password("NEO4J_PASSWORD"))
    return neo4j.GraphDatabase.driver(f"bolt://127.0.0.1:{port}", auth=auth)


def connect_postgres(password: str | None = None) -> psycopg.Connection:
    return psycopg.connect(
        host="127.0.0.1",
        port=5432,
        dbname="fraudai",
        user="fraudai",
        password=password or _password("POSTGRES_PASSWORD"),
        connect_timeout=10,
    )
