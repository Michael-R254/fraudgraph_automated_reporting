# FraudAI

Ranks motor insurance claims for fraud review, shows the connections behind each flag, and makes reports in which every figure points to its evidence. The system flags *potential* fraud. A person makes every decision.

**All the data is simulated.** A good result here shows that the method finds a pattern planted on purpose. It does not show that it catches real fraud.

## Watch the demo

https://github.com/user-attachments/assets/4d831b5b-8e9b-4472-afaf-83ef37afcb47


This 101-second video follows one claim through the Neo4j graph, the three reports and the n8n review form, then gives the results. An LLM writes the summary in a report, and if it cannot, a code-based set of rules writes it instead. Code fills in everything else. It has captions, and the voice is AI-generated. The n8n scene is a drawing made from the workflow file, and its decision is a replay. If it does not play here, [download it](docs/video/fraudai-demo.mp4?raw=true).

## Try it

You need [Git](https://git-scm.com/) and [uv](https://docs.astral.sh/uv/). You do not need Docker, passwords or an LLM key. In a terminal:

```
git clone https://github.com/Michael-R254/fraudgraph_automated_workflow.git
cd fraudgraph_automated_workflow
uv run python -m fraudai.reports.demo
```

The first run downloads Python packages. The demo then:

1. shows the results for both datasets
2. checks that four evidence packs are unchanged, and refuses a copy with one number changed
3. writes four investigator reports to `output/demo/`, to open in a browser
4. builds a guided tour in `output/tour/` and opens it in your browser

The tour takes about five minutes. It follows one claim from the simulator to a person's decision, in nine steps. Two steps run when the tour is built: a file with an answer column is refused, and an evidence pack with one number changed is refused. The review is a replay of the n8n form: its decisions are labelled "Demo replay, not saved" and are never written to a database. The `output/tour/` folder works on its own, so it can be zipped and opened on any computer.

It uses saved results and does not work out the ranking again. The full steps are below.

To see the reports without running anything, look at the [example reports](docs/example-reports.md) for one claim, with a section-by-section guide to how each is built.

## What it found

The same method was tested on two simulated datasets with the same claims and connections. In one, fraud was made more likely near other fraud. In the other, it was not. A sound method should find that connections help in the first and not in the second.

Share of the fraud found by checking the top 10% of claims. By chance it would be 10%.

| Ranking | Effect planted: development | Effect planted: final test | No effect: development | No effect: final test |
| --- | --- | --- | --- | --- |
| Claim amount only | 11% | 10% | 11% | 10% |
| Claim details | 36% | 38% | 24% | 24% |
| Adding connections | 39% | 38% | 23% | 25% |
| Adding connections and confirmed cases | **52%** | **49%** | **22%** | **25%** |

- Most of the gain came from links to cases already confirmed as fraud. Here 80% of claims have a known answer. A real insurer would know far fewer, so its gain would probably be smaller.
- These are averages over repeated tests. The final test used a second, sealed pair of datasets, opened once with rules fixed in advance. It passed the same rule, but connections added less than half as much as on the development pair (PR-AUC +0.069 against +0.154), and connections alone added almost nothing.
- The [full results](docs/model-document.md) include the spread and the poor results.

## How it works

1. **Load:** check the claims, and refuse any file that could contain the answers.
2. **Connect:** build a Neo4j graph of claims, garages, brokers and people.
3. **Flag:** work out four signals. Each has a plain reason and a possible innocent explanation.
4. **Rank:** put new claims in order with a simple model that leaves out age and gender.
5. **Lock:** save the evidence for each listed claim with a fingerprint, so any change is noticed and an old flag can be rebuilt.
6. **Report:** make web pages from the locked evidence for three readers: an investigator, a claims handler and an auditor.

A small LLM on your own computer can add a short summary. Code chooses what it must cover and blocks any sentence that does not match the evidence. The reports work without it. The [results](docs/results.md) include its limits.

**Human review:** a form in n8n shows a person the reports and records their decision through a small API. n8n holds no fraud logic. Decisions are kept in their own table and appear in the auditor report. The [roadmap](ROADMAP.md) shows progress.

## How an insurer could use it

This project runs on simulated data. The diagram shows how the same steps could fit into an insurer's claims process. Solid arrows are what the project does now. Dashed arrows are what an insurer would add.

```mermaid
flowchart TD
    A["New claims, with the policyholders,<br/>garages, brokers and other people on them"] --> B["Load and check<br/>refuse any answer column, replace names with codes"]
    B --> C[("Graph of claims and the<br/>parties they share (Neo4j)")]
    C --> D["Four signals and a ranking model<br/>code works out every number"]
    D --> E["Review list:<br/>the top 10% of new claims"]
    E --> F[("Locked evidence pack,<br/>with a fingerprint (Postgres)")]
    F --> G["Reports for an investigator, a claims handler and an auditor<br/>with an optional summary, checked against the evidence"]
    G --> H{"A person reviews the claim<br/>in the n8n form"}
    H -->|confirm| I["Passed to an investigator"]
    H -->|request more information| J["Waits for the missing details"]
    H -->|dismiss| K["Carries on through the<br/>normal claims process"]
    H --> M[("Every decision kept permanently<br/>and shown in the auditor report")]
    J -.->|details arrive| H
    I -.->|the investigation confirms a case| L["Confirmed cases"]
    L -.->|used by signal S1 and<br/>the next model training| D
```

The system only decides the order in which claims are looked at. It never turns a claim down: a person makes every decision, and every flag shows its evidence and an innocent explanation. Before real use, an insurer would need its own data, a fresh test of the method on it, a login for the review form and a privacy assessment ([a practice one is here](docs/dpia-mock.md)).

## Why it starts with a negative result

The first version used public healthcare claims. A rule agreed in advance said to build a graph only if connections between providers helped find labelled ones. They did not, so it was not built. The [results](docs/model-document.md) are kept, and the code is under the Git tag `healthcare-study`.

## Run everything

You also need [Docker Desktop](https://www.docker.com/products/docker-desktop/).

1. Copy `.env.example` to `.env` and replace the three placeholder values, as its comments say.
2. Start the databases: `docker compose up -d --wait neo4j postgres`
3. Make the data, which takes a few minutes: `uv run python simulator/make_data.py`
4. Load the graph: `uv run python -m fraudai.graph.load`
5. Compare the rankings: `uv run python -m fraudai.ranking.compare`
6. Save a run and its evidence packs: `uv run python -m fraudai.audit.store`
7. Make the three reports, using the run number from step 6: `uv run python -m fraudai.reports.render RUN 46_network/2692_11`
8. Run the tests: `uv run pytest`

For summaries in step 7, also install [Ollama](https://ollama.com/download) and run `ollama pull granite4.2:8b`.

### Try the review form

After step 6, a person can review a listed claim in [n8n](https://n8n.io/), which runs in Docker on your computer only.

1. Start n8n too: `docker compose up -d --wait`
2. Open http://localhost:5678 and create an n8n login. It is stored on your computer only.
3. Create a new workflow, then use its **⋯** menu, top right, to **Import from File…** and choose `n8n/workflows/review.json`.
4. Give it the review key. Open the **Save the decision** box and, under Header Auth, click **Connect to Header Auth**. Set the name to `X-Review-Key`, and the value to the text after `REVIEW_API_KEY=` in your `.env`, without the `=`. Watch that your browser does not autofill the value with a saved password, then click **Save**. The credential's own name does not matter.
5. Start the API in its own terminal: `uv run python -m fraudai.api.main` (Ctrl+C stops it).
6. Click **Execute workflow**. The form opens in a new tab. Enter your initials, the run number from step 6 and a claim the run listed, such as `46_network/2692_11`, then choose a decision. Decisions are permanent, and the auditor report from step 7 shows them.

## Read more

- [SPEC.md](SPEC.md): what is being built and why
- [ROADMAP.md](ROADMAP.md): the nine stages and progress so far
- [docs/decision-log.md](docs/decision-log.md): choices made and the reasons
- [docs/report-quality-audit.md](docs/report-quality-audit.md): how the reports were tested, what was wrong and what still is

## How this was built

I built this project with an AI coding assistant, Claude Code, as a way to learn. I agreed the rules in [CLAUDE.md](CLAUDE.md), agreed every decision and pass mark in the [decision log](docs/decision-log.md) before seeing results, and reviewed the results. The assistant wrote most of the code and explained it as we went.

## Licence

This project's code is under the [MIT licence](LICENSE). The data is made with [iFraudSimulator](https://github.com/BavoDC/iFraudSimulator) by Campo and Antonio, which is GPL-3: the Docker image downloads one fixed version, and none of its code is copied here. n8n runs from its own Docker image, under [n8n's Sustainable Use License](https://github.com/n8n-io/n8n/blob/master/LICENSE.md).

This is a personal portfolio project. It is not for live use.
