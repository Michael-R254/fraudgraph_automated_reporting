import dataclasses
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

from fraudai.api import main
from fraudai.evidence.pack import lock
from fraudai.reports.llm import FAILED, UNREACHABLE, Summary
from fraudai.reports.render import KINDS, report
from tests.unit.test_render import RUN, facts

LOCKED = lock("x/A1", facts())
REPORT = "/runs/7/reports/x/A1/handler"


class FakeConnection:
    read_only = False

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


@pytest.fixture
def api(monkeypatch):
    """The API with one saved claim, no database and an LLM that must not be asked."""

    def read_pack(connection, run_id, pack_id):
        assert connection.read_only
        if (run_id, pack_id) != (7, "x/A1"):
            raise LookupError(f"run {run_id} has no pack called {pack_id}")
        return LOCKED

    def summarise(pack):
        raise AssertionError("nobody asked for a summary")

    monkeypatch.setattr(main, "connect_postgres", FakeConnection)
    monkeypatch.setattr(main, "read_pack", read_pack)
    monkeypatch.setattr(main, "read_run", lambda connection, run_id: RUN)
    monkeypatch.setattr(main, "summarise", summarise)
    return TestClient(main.app, base_url="http://127.0.0.1:8000")


def fails_with(problem):
    def fail(*_):
        raise problem

    return fail


@pytest.mark.parametrize("kind", KINDS)
def test_each_report_is_the_same_page_as_the_command_makes(api, kind):
    answer = api.get(f"/runs/7/reports/x/A1/{kind}")
    assert answer.status_code == 200
    assert answer.headers["content-type"].startswith("text/html")
    assert answer.text == report(kind, LOCKED, RUN)


@pytest.mark.parametrize("path", ["/runs/8/reports/x/A1/handler", "/runs/7/reports/x/B2/handler"])
def test_an_unknown_run_or_claim_is_not_found(api, path):
    answer = api.get(path)
    assert answer.status_code == 404
    assert "has no pack" in answer.json()["detail"]


@pytest.mark.parametrize(
    "path",
    [
        "/runs/7/reports/x/A1/manager",
        "/runs/seven/reports/x/A1/handler",
        "/runs/0/reports/x/A1/handler",
        f"/runs/{2**63}/reports/x/A1/handler",
        "/runs/7/reports/x/A1%00/handler",
        "/runs/7/reports/x/A1'--/handler",
    ],
)
def test_a_request_that_makes_no_sense_is_refused(api, path):
    assert api.get(path).status_code == 422


def test_a_database_that_is_off_is_could_not_check_and_not_not_found(api, monkeypatch):
    problem = psycopg.OperationalError("connection details")
    monkeypatch.setattr(main, "connect_postgres", fails_with(problem))
    answer = api.get(REPORT)
    assert answer.status_code == 503
    assert answer.json()["detail"].startswith("Could not check")
    assert "connection details" not in answer.text


def test_no_saved_runs_at_all_is_not_found(api, monkeypatch):
    monkeypatch.setattr(main, "read_pack", fails_with(psycopg.errors.UndefinedTable()))
    assert api.get(REPORT).status_code == 404


def test_a_pack_changed_after_locking_gives_no_report(api, monkeypatch):
    changed = dataclasses.replace(LOCKED, content=LOCKED.content.replace("1234.5", "9.5"))
    assert changed.content != LOCKED.content
    monkeypatch.setattr(main, "read_pack", lambda *_: changed)
    answer = api.get(REPORT)
    assert answer.status_code == 500
    assert "changed after locking" in answer.json()["detail"]


@pytest.mark.parametrize("status", [UNREACHABLE, FAILED])
def test_a_report_still_comes_when_the_llm_fails(api, monkeypatch, status):
    failed = Summary(status)
    monkeypatch.setattr(main, "summarise", lambda pack: failed)
    answer = api.get(REPORT + "?summary=true")
    assert answer.status_code == 200
    assert answer.text == report("handler", LOCKED, RUN, failed)
    assert status in answer.text


@pytest.mark.parametrize("name", ["example.com", "192.168.1.5:8000", "127.0.0.1.example.com"])
def test_other_computer_names_are_refused(api, name):
    assert api.get(REPORT, headers={"Host": name}).status_code == 400


@pytest.mark.parametrize("name", ["localhost:8000", "host.docker.internal:8000"])
def test_this_computers_names_are_allowed(api, name):
    assert api.get(REPORT, headers={"Host": name}).status_code == 200


def test_nothing_can_be_sent_to_it(api):
    assert api.post(REPORT).status_code == 405


def test_it_listens_only_to_this_computer():
    assert 'uvicorn.run(app, host="127.0.0.1"' in Path(main.__file__).read_text(encoding="utf-8")
