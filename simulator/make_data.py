"""Makes both pairs of motor datasets in Docker and checks them against checksums.txt.

Existing files are never replaced. If they are already there, this checks that remaking them
gives exactly the same files. It takes about three minutes and never displays an answer.

Run it:  uv run python simulator/make_data.py
"""

import hashlib
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fraudai.settings import ROOT, load_settings

HERE = Path(__file__).parent
IMAGE = "fraudai-simulator"
TARGETS = {"raw": ROOT / "data" / "raw" / "motor", "labels": ROOT / "data" / "labels" / "motor"}


def make(kind: str, seed: int, output: Path) -> None:
    mounts = [arg for f in TARGETS for arg in ("-v", f"{(output / f).as_posix()}:/{f}")]
    limits = ["--network", "none", "--cpus", "4", "--memory", "3500m"]
    command = ["docker", "run", "--rm", *limits, *mounts, IMAGE]
    result = subprocess.run(
        [*command, "Rscript", "/generate.R", kind, str(seed)],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode:
        raise RuntimeError(f"seed {seed} {kind} failed:\n{result.stderr[-2000:]}")
    print(result.stdout.strip())


def checksum(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    settings = load_settings()
    recorded = dict(
        reversed(line.split()) for line in (HERE / "checksums.txt").read_text().splitlines()
    )
    subprocess.run(["docker", "build", "-q", "-t", IMAGE, str(HERE)], check=True)
    with tempfile.TemporaryDirectory() as folder:
        output = Path(folder)
        for name in TARGETS:
            (output / name).mkdir()
        jobs = [
            (kind, seed)
            for seed in (settings.development_seed, settings.final_seed)
            for kind in ("network", "no_network")
        ]
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda job: make(*job, output), jobs))

        made = {f"{name}/{p.name}": p for name in TARGETS for p in (output / name).iterdir()}
        wrong = [n for n in sorted(made | recorded) if n not in made or n not in recorded]
        wrong += [n for n, p in made.items() if n in recorded and checksum(p) != recorded[n]]
        if wrong:
            raise SystemExit(f"These do not match checksums.txt, so nothing was saved: {wrong}")
        for name, path in made.items():
            kind, file = name.split("/")
            target = TARGETS[kind] / file
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(path, target)
                target.chmod(0o444)  # read-only
            elif checksum(target) != recorded[name]:
                raise SystemExit(f"{target} has been changed. It was left alone.")
    print(f"All {len(made)} files match checksums.txt.")


if __name__ == "__main__":
    main()
