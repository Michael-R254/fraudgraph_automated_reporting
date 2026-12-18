# FraudAI

Ranks healthcare providers for fraud review, using a graph of public claims data, and writes reports in which every statement points to its evidence. The system flags *potential* fraud. A person makes every decision.

**Status:** stage 1 of 8, project setup. The databases and tests run. No fraud detection is built yet.

## Run it

You need Git, [Docker Desktop](https://www.docker.com/products/docker-desktop/) and [uv](https://docs.astral.sh/uv/).

1. Copy `.env.example` to `.env` and set two different passwords.
2. Start the databases: `docker compose up -d --wait`
3. Install the packages and run the tests: `uv run pytest`

## Read more

- [SPEC.md](SPEC.md): what is being built and why
- [ROADMAP.md](ROADMAP.md): the eight stages and progress so far
- [FILES_NEEDED.md](FILES_NEEDED.md): data and keys you must supply
- [docs/decision-log.md](docs/decision-log.md): choices made and the reasons

This is a personal portfolio project on a public benchmark dataset. It is not for live use.
