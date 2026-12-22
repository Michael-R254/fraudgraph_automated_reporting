"""Saves runs and evidence packs, and rebuilds an old flag to check it (decision 39).

Both databases must be running.

Save a run for each dataset:  uv run python -m fraudai.audit.store
Rebuild one old flag:         uv run python -m fraudai.audit.store 1 46_network/2692_11
"""

import subprocess
import sys
from dataclasses import asdict
from pathlib import Path

import neo4j
import psycopg
from psycopg.types.json import Jsonb

from fraudai.db import connect_neo4j, connect_postgres
from fraudai.evidence.pack import LockedPack, build, lock
from fraudai.graph.load import development_data, refuse_other_loads
from fraudai.ranking.model import Review, read_s2, review
from fraudai.ranking.split import answers_fingerprint
from fraudai.settings import ROOT, Settings, load_settings
from fraudai.signals import COULD_NOT_CHECK

SAME, DIFFERENT = "same", "different"
# Everything that can change a pack, apart from settings. Reports, the API and decisions only
# read packs. uv.lock is included, so a new package still counts as a change.
CODE = [
    "src",
    ":(exclude)src/fraudai/reports",
    ":(exclude)src/fraudai/api",
    ":(exclude)src/fraudai/audit/decisions.py",
    "cypher",
    "uv.lock",
]


def _git(*arguments: str, folder: Path) -> subprocess.CompletedProcess:
    command = ["git", *arguments]
    return subprocess.run(command, cwd=folder, capture_output=True, text=True, check=False)


def code_version(folder: Path = ROOT) -> str:
    found = _git("rev-parse", "HEAD", folder=folder)
    if found.returncode:
        raise RuntimeError("Git could not say which version of the code this is")
    return found.stdout.strip()


def code_differs(commit: str, folder: Path = ROOT) -> bool:
    """True if the code here is not exactly the code in that commit, or Git cannot tell."""
    edited = _git("diff", "--quiet", commit, "--", *CODE, folder=folder).returncode != 0
    added = _git("ls-files", "--others", "--exclude-standard", "--", *CODE, folder=folder)
    return edited or added.returncode != 0 or bool(added.stdout.strip())


def apply_schema(connection: psycopg.Connection) -> None:
    connection.execute(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))


def save_run(
    connection: psycopg.Connection,
    result: Review,
    settings: Settings,
    answers: str,
    commit: str,
    unsaved_code: bool,
) -> int:
    """Save the run and its packs, all or nothing. An unchanged pack is linked, not saved again."""
    claims = result.ranked.loc[result.ranked["for_review"], "ClaimID"]
    facts = {f"{result.dataset}/{claim}": build(result, claim) for claim in claims}
    with connection.transaction():
        run_id = connection.execute(
            "INSERT INTO runs (dataset, data_fingerprint, answers_fingerprint, settings,"
            " code_version, unsaved_code) VALUES (%s, %s, %s, %s, %s, %s) RETURNING run_id",
            (
                result.dataset,
                result.data_fingerprint,
                answers,
                Jsonb(asdict(settings)),
                commit,
                unsaved_code,
            ),
        ).fetchone()[0]
        latest = {
            row[0]: LockedPack(*row)
            for row in connection.execute(
                "SELECT DISTINCT ON (pack_id) pack_id, version, content, fingerprint FROM packs"
                " WHERE pack_id = ANY(%s) ORDER BY pack_id, version DESC",
                (list(facts),),
            )
        }
        packs = [lock(pack_id, pack, latest.get(pack_id)) for pack_id, pack in facts.items()]
        with connection.cursor() as cursor:
            cursor.executemany(
                "INSERT INTO packs (pack_id, version, content, fingerprint)"
                " VALUES (%s, %s, %s, %s)",
                [
                    (p.pack_id, p.version, p.content, p.fingerprint)
                    for p in packs
                    if p is not latest.get(p.pack_id)
                ],
            )
            cursor.executemany(
                "INSERT INTO run_packs (run_id, pack_id, version) VALUES (%s, %s, %s)",
                [(run_id, p.pack_id, p.version) for p in packs],
            )
    return run_id


def read_pack(connection: psycopg.Connection, run_id: int, pack_id: str) -> LockedPack:
    """The exact version of a pack that a run used."""
    row = connection.execute(
        "SELECT pack_id, version, content, fingerprint FROM packs"
        " JOIN run_packs USING (pack_id, version) WHERE run_id = %s AND pack_id = %s",
        (run_id, pack_id),
    ).fetchone()
    if row is None:
        raise LookupError(f"run {run_id} has no pack called {pack_id}")
    return LockedPack(*row)


def rebuild(
    connection: psycopg.Connection, session: neo4j.Session, run_id: int, pack_id: str
) -> tuple[str, str]:
    """Make an old pack again from the run's record. Gives the result and the reason."""
    saved = read_pack(connection, run_id, pack_id)
    try:
        saved.read()
    except ValueError as problem:
        return DIFFERENT, f"The saved pack cannot be trusted: {problem}."
    dataset, data, answers, stored, commit, unsaved_code = connection.execute(
        "SELECT dataset, data_fingerprint, answers_fingerprint, settings, code_version,"
        " unsaved_code FROM runs WHERE run_id = %s",
        (run_id,),
    ).fetchone()

    if unsaved_code:
        return COULD_NOT_CHECK, "The run used code changes that were never saved in Git."
    if code_differs(commit):
        return COULD_NOT_CHECK, f"The code has changed. The run used commit {commit[:7]}."
    settings = Settings(**stored)
    # A record must never be a way to open the sealed final pair.
    if settings.development_seed != load_settings().development_seed:
        return COULD_NOT_CHECK, "The run used a different development pair."
    kind = dataset.removeprefix(f"{settings.development_seed}_")
    if answers_fingerprint(settings.development_seed, kind, settings) != answers:
        return COULD_NOT_CHECK, "The answers file has changed since the run."
    try:
        result = make_review(session, kind, settings)
    except RuntimeError as problem:
        return COULD_NOT_CHECK, f"The graph is not the one the run used: {problem}."
    if result.data_fingerprint != data:
        return COULD_NOT_CHECK, "The claims or links file has changed since the run."
    try:
        again = lock(pack_id, build(result, pack_id.split("/")[1]))
    except ValueError as problem:
        return DIFFERENT, f"The pack could not be made again: {problem}."
    if again.content != saved.content:
        return DIFFERENT, "At least one fact is not the same."
    return SAME, f"Version {saved.version} was rebuilt exactly."


def make_review(session: neo4j.Session, kind: str, settings: Settings) -> Review:
    """The review list, after checking that the graph was loaded from the current files."""
    session.execute_read(refuse_other_loads, development_data()[1])
    return review(session, kind, read_s2(session, settings), settings)


def main() -> None:
    settings = load_settings()
    with connect_neo4j() as driver, driver.session() as session, connect_postgres() as connection:
        if len(sys.argv) == 3:
            status, reason = rebuild(connection, session, int(sys.argv[1]), sys.argv[2])
            print(f"{status.upper()}: {reason}")
            return
        apply_schema(connection)
        commit = code_version()
        unsaved_code = code_differs(commit)
        for kind in ("network", "no_network"):
            result = make_review(session, kind, settings)
            answers = answers_fingerprint(settings.development_seed, kind, settings)
            run_id = save_run(connection, result, settings, answers, commit, unsaved_code)
            total, new = connection.execute(
                "SELECT count(*), count(*) FILTER (WHERE NOT EXISTS (SELECT FROM run_packs old"
                " WHERE old.run_id < %s AND (old.pack_id, old.version) = (r.pack_id, r.version)))"
                " FROM run_packs r WHERE run_id = %s",
                (run_id, run_id),
            ).fetchone()
            print(f"Run {run_id}, {result.dataset}: {total} packs, {new} of them new. Simulated.")
        if unsaved_code:
            print("The code has unsaved changes, so these runs cannot be rebuilt later.")


if __name__ == "__main__":
    main()
