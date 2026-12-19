# FraudAI

Ranks motor insurance claims for fraud review, shows the connections behind each flag, and writes reports in which every statement points to its evidence. The system flags *potential* fraud. A person makes every decision.

**All the data is simulated.** A good result here shows that the method finds a pattern planted on purpose. It does not show that it catches real fraud.

**Status:** stage 5 of 8 is complete. The claims graph, four signals, the ranking and locked evidence packs are built. On simulated data, connections between claims improved the ranking where a network effect was planted and added nothing where it was not. See the [results](docs/model-document.md). The investigator report works without an LLM. The other reports are not built yet.

## Why it starts with a negative result

The first version used public healthcare claims. A rule agreed in advance said to build a graph only if connections between providers helped find labelled ones. They did not, so it was not built. The [results](docs/model-document.md) are kept, and the code is under the Git tag `healthcare-study`.

The motor version tests the method where the answer is known: one dataset has a planted network effect and one does not. A sound method should find it in the first and nothing in the second.

## Run it

You need Git, [Docker Desktop](https://www.docker.com/products/docker-desktop/) and [uv](https://docs.astral.sh/uv/).

1. Copy `.env.example` to `.env` and set two different passwords.
2. Start the databases: `docker compose up -d --wait`
3. Make the data, which takes a few minutes: `uv run python simulator/make_data.py`
4. Load the graph: `uv run python -m fraudai.graph.load`
5. Run the tests: `uv run pytest`

## Read more

- [SPEC.md](SPEC.md): what is being built and why
- [ROADMAP.md](ROADMAP.md): the eight stages and progress so far
- [FILES_NEEDED.md](FILES_NEEDED.md): keys and accounts you must supply
- [docs/decision-log.md](docs/decision-log.md): choices made and the reasons

This is a personal portfolio project. It is not for live use. The data is made with [iFraudSimulator](https://github.com/BavoDC/iFraudSimulator) by Campo and Antonio.
