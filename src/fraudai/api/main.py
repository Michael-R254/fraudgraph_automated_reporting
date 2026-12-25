"""Lets n8n fetch reports and save a reviewer's decision (decisions 45 and 47).

It works out nothing. Reports come from saved packs. Decisions go in their own table.

Start it (Postgres must be running):  uv run python -m fraudai.api.main
Then open:  http://127.0.0.1:8000/runs/21/reports/46_network/2692_11/handler

Add ?summary=true to ask the LLM for a summary, which takes several seconds.
Saving a decision needs the REVIEW_API_KEY from .env, sent as the X-Review-Key header.
"""

import hmac
from typing import Annotated, Literal

import psycopg
import uvicorn
from fastapi import FastAPI, Header, HTTPException, Path, Response
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict, StringConstraints
from starlette.middleware.trustedhost import TrustedHostMiddleware

from fraudai.audit.decisions import DECISIONS, RECORDED, history, record
from fraudai.audit.store import read_pack
from fraudai.db import _password, connect_postgres
from fraudai.reports import llm
from fraudai.reports.llm import NO_SUMMARY, log_verification, summarise
from fraudai.reports.render import KINDS, read_run, report

# The names this computer may be called by. The last is what Docker containers call it.
# Anything else is refused, which helps stop a website in the owner's browser reading reports.
NAMES = ["127.0.0.1", "localhost", "host.docker.internal"]
NOT_SET_UP = "the database has not been set up. Save a run first"

RunID = Annotated[int, Path(ge=1, le=2**63 - 1)]  # the largest number Postgres can look up
Name = Annotated[str, Path(pattern=r"^\w+$")]

# No openapi_url also switches off FastAPI's help pages, which load code from the internet.
app = FastAPI(title="FraudAI reports", openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=NAMES)


class Decision(BaseModel):
    """What n8n sends. Anything else, or anything extra, is refused."""

    model_config = ConfigDict(extra="forbid")
    decision: Literal[DECISIONS]
    reviewer: Annotated[str, StringConstraints(pattern=r"^[A-Za-z]{2,4}$")]  # initials
    note: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


@app.get("/runs/{run_id}/reports/{dataset}/{claim}/{kind}", response_class=HTMLResponse)
def get_report(
    run_id: RunID, dataset: Name, claim: Name, kind: Literal[KINDS], summary: bool = False
) -> str:
    try:
        with connect_postgres() as connection:
            connection.read_only = True
            locked = read_pack(connection, run_id, f"{dataset}/{claim}")
            run = read_run(connection, run_id)
            decisions = history(connection, run_id, locked.pack_id) if kind == "auditor" else None
    except LookupError as problem:
        raise HTTPException(404, f"Not found: {problem}.") from problem
    except psycopg.errors.UndefinedTable as problem:
        raise HTTPException(503, f"Could not check: {NOT_SET_UP}.") from problem
    except psycopg.OperationalError as problem:
        raise HTTPException(503, "Could not check: the database is not available.") from problem
    try:
        pack = locked.read()
    except ValueError as problem:
        raise HTTPException(500, f"No report: {problem}.") from problem
    # The database is closed by now, so a slow summary does not hold a connection open.
    written = summarise(pack) if summary else NO_SUMMARY
    if written.trail:
        log_verification(locked, run_id, written, llm.LOG)
    return report(kind, locked, run, written, decisions)


def review_key() -> str | None:
    """The key from .env, or None if it is not set. It is never printed."""
    try:
        return _password("REVIEW_API_KEY")
    except RuntimeError:
        return None


@app.post("/runs/{run_id}/decisions/{dataset}/{claim}", status_code=201)
def post_decision(
    run_id: RunID,
    dataset: Name,
    claim: Name,
    body: Decision,
    response: Response,
    x_review_key: Annotated[str | None, Header()] = None,
) -> dict:
    expected = review_key()
    # Refused, never let through, when no key is set.
    if expected is None:
        raise HTTPException(503, "Could not record: REVIEW_API_KEY is not set in .env.")
    # compare_digest takes as long whatever the key, so timing gives nothing away.
    if x_review_key is None or not hmac.compare_digest(x_review_key.encode(), expected.encode()):
        raise HTTPException(401, "Not recorded: the review key is missing or wrong.")
    try:
        with connect_postgres() as connection:
            result, decision_id = record(
                connection,
                run_id,
                f"{dataset}/{claim}",
                body.decision,
                body.reviewer.upper(),
                body.note,
            )
    except LookupError as problem:
        raise HTTPException(404, f"Not recorded: {problem}.") from problem
    except psycopg.errors.UndefinedTable as problem:
        raise HTTPException(503, f"Could not record: {NOT_SET_UP}.") from problem
    except psycopg.OperationalError as problem:
        raise HTTPException(503, "Could not record: the database is not available.") from problem
    if result != RECORDED:
        response.status_code = 200
    return {"result": result, "decision_id": f"D{decision_id}"}


if __name__ == "__main__":
    # 127.0.0.1 means this computer only.
    uvicorn.run(app, host="127.0.0.1", port=8000)
