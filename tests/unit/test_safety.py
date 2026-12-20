"""Checks that private files stay out of Git and the databases stay off the network."""

import json
import subprocess

import pytest

from fraudai.settings import ROOT


def run(*command):
    return subprocess.run(command, check=False, cwd=ROOT, capture_output=True, text=True)


@pytest.mark.parametrize(
    "path",
    [
        ".env",
        "data/raw/claims.csv",
        "data/labels/labels.csv",
        "data/processed/claims.parquet",
        "data/sample/claims.csv",
        "downloads/claims.csv",
        "output/reports/report.html",
    ],
)
def test_private_files_are_ignored_by_git(path):
    assert run("git", "check-ignore", "--no-index", path).returncode == 0


def test_env_example_is_shared_and_holds_only_placeholders():
    assert run("git", "check-ignore", "--no-index", ".env.example").returncode == 1
    for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            name, _, value = line.partition("=")
            # Name only in the message, so a real secret would not be printed.
            assert value.startswith("replace-me"), f"{name} is not a placeholder"


def test_database_ports_are_private():
    # Uses .env.example, so the real passwords are never read here.
    command = "docker compose --env-file .env.example config --format json"
    result = run(*command.split())
    assert result.returncode == 0, result.stderr
    services = json.loads(result.stdout)["services"]
    for name in ("neo4j", "postgres"):
        ports = services[name]["ports"]
        assert ports, f"{name} publishes no ports"
        assert all(port.get("host_ip") == "127.0.0.1" for port in ports), f"{name} is exposed"
