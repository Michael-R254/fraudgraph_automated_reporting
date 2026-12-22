"""Records what a person decided about a flagged claim (decision 47).

Decisions are kept in their own table, never in a locked pack. Nothing here can change a pack.
"""

import psycopg
from psycopg.rows import dict_row

DECISIONS = ("confirm", "dismiss", "request more information")
RECORDED, ALREADY_RECORDED = "recorded", "already recorded"


def record(
    connection: psycopg.Connection,
    run_id: int,
    pack_id: str,
    decision: str,
    reviewer: str,
    note: str,
) -> tuple[str, int]:
    """Save a decision unless it repeats the newest one for this claim. Gives the result and ID.

    A repeat is the same choice, initials and note. It catches a request sent twice, such as a
    double click, but still lets a reviewer go back to an earlier decision after changing it.
    """
    with connection.transaction():
        # Locks this claim's row, so two requests for one claim are handled one after the other.
        # Without it, two identical requests at the same moment could both be saved.
        listed = connection.execute(
            "SELECT 1 FROM run_packs WHERE run_id = %s AND pack_id = %s FOR UPDATE",
            (run_id, pack_id),
        ).fetchone()
        if listed is None:
            raise LookupError(f"run {run_id} has no pack called {pack_id}")
        newest = connection.execute(
            "SELECT decision_id, decision, reviewer, note FROM decisions"
            " WHERE run_id = %s AND pack_id = %s ORDER BY decision_id DESC LIMIT 1",
            (run_id, pack_id),
        ).fetchone()
        if newest is not None and newest[1:] == (decision, reviewer, note):
            return ALREADY_RECORDED, newest[0]
        made = connection.execute(
            "INSERT INTO decisions (run_id, pack_id, decision, reviewer, note)"
            " VALUES (%s, %s, %s, %s, %s) RETURNING decision_id",
            (run_id, pack_id, decision, reviewer, note),
        ).fetchone()
    return RECORDED, made[0]


def history(connection: psycopg.Connection, run_id: int, pack_id: str) -> list[dict]:
    """Every decision about this claim in this run, oldest first. The last one is current."""
    with connection.cursor(row_factory=dict_row) as cursor:
        return cursor.execute(
            "SELECT decision_id, decision, reviewer, note,"
            " to_char(made_at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS') || ' UTC' AS made"
            " FROM decisions WHERE run_id = %s AND pack_id = %s ORDER BY decision_id",
            (run_id, pack_id),
        ).fetchall()
