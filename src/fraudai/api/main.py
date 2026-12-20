"""Lets n8n fetch a report from a saved run (decision 45). It only reads, and works out nothing.

Start it (Postgres must be running):  uv run python -m fraudai.api.main
Then open:  http://127.0.0.1:8000/runs/21/reports/46_network/2692_11/handler

Add ?summary=true to ask the LLM for a summary, which takes several seconds.
"""

from typing import Annotated, Literal

import psycopg
import uvicorn
from fastapi import FastAPI, HTTPException, Path
from fastapi.responses import HTMLResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from fraudai.audit.store import read_pack
from fraudai.db import connect_postgres
from fraudai.reports.llm import NO_SUMMARY, summarise
from fraudai.reports.render import KINDS, read_run, report

# The names this computer may be called by. The last is what Docker containers call it.
# Anything else is refused, which helps stop a website in the owner's browser reading reports.
NAMES = ["127.0.0.1", "localhost", "host.docker.internal"]

RunID = Annotated[int, Path(ge=1, le=2**63 - 1)]  # the largest number Postgres can look up
Name = Annotated[str, Path(pattern=r"^\w+$")]

# No openapi_url also switches off FastAPI's help pages, which load code from the internet.
app = FastAPI(title="FraudAI reports", openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=NAMES)


@app.get("/runs/{run_id}/reports/{dataset}/{claim}/{kind}", response_class=HTMLResponse)
def get_report(
    run_id: RunID, dataset: Name, claim: Name, kind: Literal[KINDS], summary: bool = False
) -> str:
    try:
        with connect_postgres() as connection:
            connection.read_only = True
            locked = read_pack(connection, run_id, f"{dataset}/{claim}")
            run = read_run(connection, run_id)
    except LookupError as problem:
        raise HTTPException(404, f"Not found: {problem}.") from problem
    except psycopg.errors.UndefinedTable as problem:
        raise HTTPException(404, "Not found: no run has been saved yet.") from problem
    except psycopg.OperationalError as problem:
        raise HTTPException(503, "Could not check: the database is not available.") from problem
    try:
        pack = locked.read()
    except ValueError as problem:
        raise HTTPException(500, f"No report: {problem}.") from problem
    # The database is closed by now, so a slow summary does not hold a connection open.
    return report(kind, locked, run, summarise(pack) if summary else NO_SUMMARY)


if __name__ == "__main__":
    # 127.0.0.1 means this computer only.
    uvicorn.run(app, host="127.0.0.1", port=8000)
