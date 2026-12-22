"""Checks that private files stay out of Git and the Docker services stay off the network."""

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


@pytest.fixture(scope="module")
def services():
    # Uses .env.example, so the real passwords are never read here.
    # --profile final includes the final pair's graph, which starts only when asked.
    command = "docker compose --env-file .env.example --profile final config --format json"
    result = run(*command.split())
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)["services"]


def test_every_service_is_open_only_to_this_computer(services):
    assert set(services) == {"neo4j", "postgres", "n8n", "neo4j_final"}
    for name, service in services.items():
        ports = service["ports"]
        assert ports, f"{name} publishes no ports"
        assert all(port.get("host_ip") == "127.0.0.1" for port in ports), f"{name} is exposed"
        assert service.get("network_mode") is None, f"{name} skips its private network"


def test_n8n_shares_no_network_with_the_databases(services):
    for database in ("neo4j", "postgres", "neo4j_final"):
        assert not set(services["n8n"]["networks"]) & set(services[database]["networks"])
