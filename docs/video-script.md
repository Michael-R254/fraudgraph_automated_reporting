# Project video: script and storyboard

An 88-second demonstration of a personal research project, for recruiters and insurance reviewers. Its main parts are the Neo4j graph, the reports the code writes automatically, and the n8n workflow that carries a claim through review. It is not a sales pitch.

The narration is an AI-generated voice. Scenes 4, 6 and 8 film the project's own pages, and scene 5 shows three of its reports side by side. Scenes 2 and 3 are drawn from real Neo4j queries. Scenes 7 and 9 are labelled as illustrations.

**On screen throughout scenes 2 to 9:** "All data is simulated. A person decides." In scenes 2 to 8, the tools behind each step are named beside it.

## Storyboard

| # | Time | On screen | Words spoken | Tools named | Source of the picture |
| --- | --- | --- | --- | --- | --- |
| 1 | 0:00–0:07 | Title card | Can links between insurance claims help find fraud? This is a personal research project, on simulated data. | | Title card |
| 2 | 0:07–0:16 | The kinds of record in the graph, how they join, and how many there are | The claims are stored in Neo4j, a graph database. Each one is joined to its policyholder, garage, broker and the people involved. | Neo4j | Counts from Neo4j |
| 3 | 0:16–0:29 | A query is typed, and the graph around claim 3120_12 grows with it: the garage, 17 more claims, then the people on them. The 11 confirmed claims turn orange. **Label: "Links drawn from real Neo4j queries"** | Start from one claim. One step away is its garage. Another step finds seventeen more claims. Eleven are confirmed in the simulated data. That's a reason to look, not a finding. | Neo4j | Links from Neo4j. Confirmed claims from the locked evidence pack, because the graph never holds the answers |
| 4 | 0:29–0:34 | The claim's four signals | Code turns links like these into signals, and a model puts the claims in order. | Python, scikit-learn | `output/tour/case.html` |
| 5 | 0:34–0:45 | The three reports appear one by one | For each claim on the list, code then writes the reports automatically. One is for an investigator, one for a claims handler, and one for an auditor. | Python, PostgreSQL, Jinja | `docs/examples/3120_12_investigator.html`, `docs/examples/3120_12_handler.html`, `output/tour/report_auditor_confirm.html` |
| 6 | 0:45–0:51 | The evidence IDs, then a "Possible innocent explanation" | Every figure points to its evidence, and every signal has a possible innocent explanation. | Python, PostgreSQL, Jinja | `docs/examples/3120_12_investigator.html` |
| 7 | 0:51–1:03 | The n8n workflow lights up step by step, with the page for each step below it. **Label: "Illustration: drawn from the project's n8n workflow file. The pages below are the tour's replay."** | n8n ties the review together. It takes the claim, fetches the report, asks a person to decide, and saves the decision. The system never turns a claim down. | n8n, FastAPI, PostgreSQL | `n8n/workflows/review.json`, with pages from `output/tour/` and `docs/examples/` |
| 8 | 1:03–1:16 | The "What it found" table: +0.1536, then +0.0694, then the "No effect" row | Did the links help? Where a pattern was planted, yes. The ranking measure rose by nought point one five four in development, but only nought point nought six nine in the sealed final test. Where none was planted, there was no gain. | scikit-learn | `output/tour/results.html` |
| 9 | 1:16–1:28 | The steps in an insurer's process. **Label: "Illustration: how it could fit. Not a live system."** Then an end card: the tools, "The results do not show that it catches real fraud", and "Built with an AI coding assistant, Claude Code" | An insurer could fit the same steps into its own process. That might save time, but it hasn't been measured, and it would need a fresh test on real data first. | | Drawn from the diagram in `README.md` |

**Extra caption in scene 8:** "PR-AUC: how well fraud is placed near the top of the list. Most of the gain came from links to already confirmed cases."

## Before publishing

- Say in the video's description that the voice is AI-generated.
- Do not show the auditor report in `docs/examples/`: it has the owner's initials. The video uses the tour's copy, where the reviewer is "DEMO".
- Show the GitHub address only if the repository is public by then.
- Do not say that n8n runs the graph, the ranking or the reports. It runs the review step only, and holds no fraud logic.

## Where each fact comes from

| Scene | Fact | Source |
| --- | --- | --- |
| 1 | The research question | `SPEC.md`, RQ1 |
| 2 | The kinds of record and their counts | Neo4j, which `fraudai.graph.checks` compares with the files; the links and the claims are also on `output/tour/data.html` |
| 3 | 17 other claims at Garage 144, 11 of them confirmed in the simulated data | Neo4j; `docs/example-reports.md`, "Investigator report" |
| 4 | Signals and a ranking model | `README.md`, "How it works" |
| 5 | Three reports, filled by code from one locked evidence pack | `docs/example-reports.md`, "How a report is built" |
| 6 | Evidence IDs and innocent explanations | `docs/example-reports.md`, "Parts every report shares" and "Investigator report" |
| 7 | What the workflow does; never turns a claim down | `n8n/workflows/review.json`; `README.md`, "Human review" and "How an insurer could use it" |
| 8 | PR-AUC gain +0.154 on development, +0.069 on the final pair; no-network -0.001 and -0.0006; most of the gain from confirmed cases | `docs/results.md`, RQ1 |
| 9 | The steps in the diagram; a fresh test needed; built with an AI coding assistant. No time saving has been measured, and the script says so | `README.md` |
