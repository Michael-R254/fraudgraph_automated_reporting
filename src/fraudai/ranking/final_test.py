"""Opens the sealed final pair once, with every setting frozen (decision 48).

It repeats the stage 4 comparison on seed 49, in its own temporary graph, and applies the
stage 2 rule unchanged. Whatever the result, it is reported. It is never run again.

1. Start the final pair's graph:   docker compose --profile final up -d --wait
2. Load and check it. No answers:  uv run python -m fraudai.ranking.final_test check
3. Open the answers, once:         uv run python -m fraudai.ranking.final_test run
"""

import subprocess
import sys
from datetime import UTC, datetime

import neo4j
import pandas as pd

from fraudai.audit.store import code_version
from fraudai.db import connect_neo4j
from fraudai.graph.load import fingerprint, load_graph
from fraudai.ingest.load import Loaded, load
from fraudai.ranking.compare import OUTPUT, compare
from fraudai.ranking.quick_links import decide
from fraudai.settings import ROOT, Settings, load_settings

PORT = 7688  # the final pair's own graph. The development graph is on 7687
RESULT = OUTPUT / "final_test.csv"
SPEC = {"claims": 7364, "links": 31166}  # the counts SPEC.md gives for seed 49


def unsaved_changes() -> str:
    """Anything not saved in Git, so the run is tied to one exact version of the project."""
    found = subprocess.run(
        ["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True, check=True
    )
    return found.stdout.strip()


def same_claims_and_links(first: Loaded, second: Loaded) -> bool:
    """Both datasets in a pair must hold the same claims and links. Only their file names differ."""
    links = [
        data.links.drop(columns="source_file").reset_index(drop=True) for data in (first, second)
    ]
    return first.claims["ClaimID"].equals(second.claims["ClaimID"]) and links[0].equals(links[1])


def check(driver: neo4j.Driver, settings: Settings) -> None:
    """Load the final pair's claims and links, and its graph. No answer is opened."""
    pair = {kind: load(f"{settings.final_seed}_{kind}") for kind in ("network", "no_network")}
    for kind, data in pair.items():
        counts = {"claims": len(data.claims), "links": len(data.links)}
        print(
            f"{settings.final_seed}_{kind}: {counts['claims']:,} claims, "
            f"{counts['links']:,} links, {len(data.rejected)} rows rejected"
        )
        if counts != SPEC or len(data.rejected):
            raise RuntimeError(f"the counts are not the ones in SPEC.md: {SPEC}")
        if data.claims["Broker"].isna().all():
            raise RuntimeError("every broker is missing, so the simulator failed")
    network = pair["network"]
    if not same_claims_and_links(network, pair["no_network"]):
        raise RuntimeError("the two datasets do not have the same claims and links")
    load_graph(driver, network, fingerprint(network))
    nodes = "MATCH (n) RETURN labels(n)[0] AS kind, count(n) AS total ORDER BY kind"
    for record in driver.execute_query(nodes).records:
        print(f"  {record['kind']}: {record['total']:,}")
    print("No answer was opened. The data is simulated.")


def run(driver: neo4j.Driver, settings: Settings) -> str:
    """The one opening of the final answers. Refuses if it has happened before."""
    if changes := unsaved_changes():
        raise SystemExit(f"Save every change in Git first, so the run is repeatable:\n{changes}")
    commit = code_version()
    # Made before any answer is read, and never replaced, so a second run is refused even if the
    # first one fails part-way. "x" refuses to open a file that already exists.
    try:
        record = RESULT.open("x", encoding="utf-8", newline="")
    except FileExistsError:
        raise SystemExit(f"The final pair was opened before. Its result is in {RESULT}") from None
    with record:
        opened = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
        record.write(f"# Final pair, seed {settings.final_seed}. Commit {commit}. {opened}.\n")
        record.flush()
        print(f"Final pair, seed {settings.final_seed}. All data is simulated.")
        with driver.session() as session:
            check(driver, settings)  # the graph must still hold exactly the final pair
            results, gains = compare(session, settings.final_seed, settings, final=True)
        pd.DataFrame(results).to_csv(record, index=False)
        outcome = decide(gains["network"], gains["no_network"])
        rows = [
            {"dataset": kind, "repeat": n, "gain": g}
            for kind in gains
            for n, g in enumerate(gains[kind], start=1)
        ]
        record.write(f"# The stage 2 rule, for ranking 4: {outcome}\n")
        pd.DataFrame(rows).to_csv(record, index=False)
    print(f"\nThe stage 2 rule, for ranking 4: {outcome}")
    return outcome


def main() -> None:
    if sys.argv[1:] not in (["check"], ["run"]):
        raise SystemExit("Give check or run. See the top of this file")
    settings = load_settings()
    with connect_neo4j(port=PORT) as driver:
        (check if sys.argv[1] == "check" else run)(driver, settings)


if __name__ == "__main__":
    main()
