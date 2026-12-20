"""Needs Postgres running. It only reads, and is skipped if no run has been saved."""

import pytest

from fraudai.audit.store import read_pack
from fraudai.db import connect_postgres
from fraudai.reports.render import read_run
from tests.unit.test_render import check_shared_figures


def test_every_figure_matches_in_the_reports_for_every_saved_pack():
    with connect_postgres() as connection:
        connection.read_only = True
        if connection.execute("SELECT to_regclass('runs')").fetchone()[0] is None:
            pytest.skip("no run has been saved")
        saved = connection.execute(
            "SELECT max(run_id), pack_id FROM run_packs GROUP BY pack_id, version ORDER BY pack_id"
        ).fetchall()
        if not saved:
            pytest.skip("no run has been saved")
        runs = {run_id: read_run(connection, run_id) for run_id, _ in saved}
        for run_id, pack_id in saved:
            check_shared_figures(read_pack(connection, run_id, pack_id), runs[run_id])
        with pytest.raises(LookupError):
            read_run(connection, 0)
