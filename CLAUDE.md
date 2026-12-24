# Fraud graph project

Ranks simulated motor insurance claims for fraud review and writes evidence-backed reports.
`SPEC.md` is the source of truth. `ROADMAP.md` (once written) tracks progress.

## How to work

- Read the relevant part of `SPEC.md` before starting a task.
- Work on one roadmap task at a time. Do not start a stage until the previous stage's check has passed.
- Write or update tests with every behaviour change, and run them before calling a task done.
- If the spec is unclear, contradictory or wrong about the data, stop and ask. Do not guess.
- Explain choices in plain language. The owner must be able to defend them in an interview.
- Do not add a technology that is not in the spec without asking.
- Report failed checks and weak results honestly. Never adjust a target to make it pass.

## Explain the work simply

The owner is learning as we build. Use plain English and short sentences. Explain any technical term the first time it appears, using an example from this project.

- **Before a stage:** in about five sentences, say what we are building, why it matters and how it fits the whole project.
- **Before a task:** in two or three sentences, say what you are about to do and why. Name the files you will change.
- **During a task:** speak up only for a decision, a surprise or a problem. Do not narrate every command.
- **After a task:** say what changed, how we know it works, and one thing worth understanding. Point to the most important file or function to read.
- **After a stage:** add a one-page summary to `docs/learning/stage-N.md` (kept on the owner's computer, not in Git) covering what we built, how it works, the choices we made, its limits and three likely interview questions with short answers. Then ask the owner three questions, one at a time, to check understanding.

When there is a real choice, give the options, the trade-off and your recommendation. If the owner says "simpler", explain it again with an everyday comparison and no code.

## Rules that must never be broken

- The system flags potential fraud. A person decides. Never write "fraudulent" or "guilty" about a claim or person in a report.
- Code computes every number, score and rank. The LLM only words facts from a locked evidence pack.
- Every generated sentence cites an evidence ID. Reject uncited text, unknown IDs and changed numbers.
- A report must still be produced if the LLM is unavailable.
- "Nothing found" and "could not check" are different results and must be shown differently.
- n8n coordinates only. No fraud logic goes in n8n.
- Treat data values and LLM output as untrusted: use query parameters in Cypher and SQL, and escape text before display.

## Data rules

- Raw files go in `data/raw/` and the fraud labels go in `data/labels/`. Both are read-only and never committed. Check `.gitignore` before the first commit.
- Never commit secrets. Use `.env`, and commit only `.env.example`.
- The fraud answers never enter Neo4j: `Fraud`, `Criminal`, `ExpertJudgement`, `fraudScore`, and every `n1` and `n2` column. They are used only for training and evaluation.
- One exception: signal S1 may use connected claims already confirmed as fraud, from training claims only. Never use a claim's own answer or any test claim's answer.
- Seed 49 is the sealed final pair. Do not open its answers until stage 8.
- Always report the network and no-network datasets together, and say the data is simulated.
- Split by policyholder: keep all of a policyholder's claims in the same group.
- Leave age and gender out of the ranking.
- Leave missing brokers missing. Never create a shared "Missing" node.
- Confirm real column names before writing loaders.

## Files and access

- `FILES_NEEDED.md` (kept on the owner's computer, not in Git) lists everything the owner must supply. Check it before starting a task and keep it up to date.
- If a needed file or key is missing, ask the owner and say where to save it. Never invent a substitute or use an unofficial copy.
- Never ask for a password or key in chat, and never print one. The owner adds keys to `.env`.
- Never overwrite, move or delete an existing file without asking.
- Work only inside this project folder. Do not create a second project folder inside it.

## Commands

Run these from the project folder.

| Job | Command |
| --- | --- |
| Run the demo and open the guided tour (no databases or `.env` needed) | `uv run python -m fraudai.reports.demo` |
| Remake the tour's two sample files (Postgres must be running) | `uv run python -m fraudai.reports.tour samples` |
| First-time setup | Copy `.env.example` to `.env`, set both passwords, then `uv sync` |
| Make or recheck the data (about 3 minutes) | `uv run python simulator/make_data.py` |
| Load and check the claims | `uv run python -m fraudai.ingest.load` |
| Score the baselines | `uv run python -m fraudai.ranking.baseline` |
| Run the stage 2 connection test | `uv run python -m fraudai.ranking.quick_links` |
| Start the databases and n8n | `docker compose up -d --wait` |
| Open n8n, then the "FraudAI review" workflow (start the API first) | http://localhost:5678 |
| Load the graph (databases must be running) | `uv run python -m fraudai.graph.load` |
| Check the graph against the files | `uv run python -m fraudai.graph.checks` |
| Compare the rankings and write the review list (databases must be running) | `uv run python -m fraudai.ranking.compare` |
| Build the evidence packs and show one (databases must be running) | `uv run python -m fraudai.evidence.pack` |
| Save a run and its packs, permanently (databases must be running) | `uv run python -m fraudai.audit.store` |
| Rebuild an old flag to check it | `uv run python -m fraudai.audit.store RUN DATASET/CLAIM` |
| Make the three reports from a saved pack (add `--no-llm` to leave out the summary) | `uv run python -m fraudai.reports.render RUN DATASET/CLAIM` |
| Start the API that n8n fetches reports from (Postgres must be running, Ctrl+C stops it) | `uv run python -m fraudai.api.main` |
| Test the LLM's summaries on the top 20 claims of two runs (Ollama must be running) | `uv run python -m fraudai.reports.llm RUN RUN` |
| Test the checker with planted errors (add run numbers to use saved packs) | `uv run python -m fraudai.reports.evaluate planted` |
| Compare four ways of writing summaries on 20 claims (Ollama must be running, several minutes) | `uv run python -m fraudai.reports.evaluate compare 20 104 105` |
| Start the final pair's graph (task 8.2 only) | `docker compose --profile final up -d --wait` |
| Check the final pair's counts and load its graph, opening no answers | `uv run python -m fraudai.ranking.final_test check` |
| Open the final pair's answers, once only, from committed code | `uv run python -m fraudai.ranking.final_test run` |
| Stop them and keep the data | `docker compose down` (add `--profile final` to stop the final pair's graph too) |
| Run all tests (databases must be running) | `uv run pytest` |
| Run only the fast tests | `uv run pytest tests/unit` |
| Check code style | `uv run ruff check .` and `uv run ruff format --check .` |
| Fix code layout | `uv run ruff format .` |

Never run `docker compose down -v` without asking. It deletes everything in both databases and in n8n, including its login and workflows.
