"""Needs Postgres running. It only reads."""

import pytest
from fastapi.testclient import TestClient

from fraudai.api.main import app
from fraudai.audit.decisions import history
from fraudai.audit.store import read_pack
from fraudai.db import connect_postgres
from fraudai.reports.render import KINDS, read_run, save

API = TestClient(app, base_url="http://127.0.0.1:8000")


def test_an_unknown_claim_is_not_found_and_no_tables_is_could_not_check():
    # GitHub's checks start with no tables, so this must hold either way.
    with connect_postgres() as connection:
        set_up = connection.execute("SELECT to_regclass('runs')").fetchone()[0] is not None
    answer = API.get(f"/runs/{2**63 - 1}/reports/x/A1/handler")
    if set_up:
        assert answer.status_code == 404
    else:
        assert answer.status_code == 503
        assert "not been set up" in answer.json()["detail"]


def test_a_fetched_report_matches_the_file_the_command_saves(tmp_path):
    with connect_postgres() as connection:
        connection.read_only = True
        if connection.execute("SELECT to_regclass('runs')").fetchone()[0] is None:
            pytest.skip("no run has been saved")
        # One claim from every run.
        saved = connection.execute(
            "SELECT run_id, min(pack_id) FROM run_packs GROUP BY run_id"
        ).fetchall()
        if not saved:
            pytest.skip("no run has been saved")
        for run_id, pack_id in saved:
            locked, run = read_pack(connection, run_id, pack_id), read_run(connection, run_id)
            for kind in KINDS:
                answer = API.get(f"/runs/{run_id}/reports/{pack_id}/{kind}")
                assert answer.status_code == 200
                decisions = history(connection, run_id, pack_id)
                page = save(locked, tmp_path, kind, run, decisions=decisions)
                page = page.read_text(encoding="utf-8")
                assert answer.text == page
