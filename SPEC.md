# Motor fraud graph: problem specification

Approved 18 December 2026. It replaces the healthcare spec, which is kept under the Git tag `healthcare-study`.

## Summary

This project ranks motor insurance claims for human review, shows the connections behind each flag, and writes reports in which every statement points to its evidence. The claims are simulated. A person makes every decision.

**Why it changed.** We first tested the idea on public healthcare claims. Connections between providers added nothing beyond billing volume, so our pre-agreed rule said stop. The result is in `docs/model-document.md`.

**What is different now.** In simulated data we know the true answer, because we choose it. So we use two datasets with the same claims and the same connections:

| Dataset | Is fraud more likely near other fraud? | What a sound method should find |
| --- | --- | --- |
| Network | Yes, planted on purpose | Connections help |
| No network | No | Connections do not help |

**What this can show:** that the method finds a known pattern and stays quiet when there is none. **What it cannot show:** that it catches real fraud. Every results page must say so.

## Questions

1. **RQ1:** Do connections find fraud that claim details miss when the effect is there, and nothing when it is not?
2. **RQ2:** Can generated reports stay fully traceable to the locked evidence?
3. **RQ3:** Do reports tailored to a reader support better decisions than one generic summary?

## Readers

| Reader | Decision | What they need |
| --- | --- | --- |
| Fraud investigator | Is this worth investigating, and where do I start? | Reasons, connections, innocent explanations, suggested checks |
| Claims handler | What do I do with this case now? | One-page summary and next action |
| Auditor | Was this flag fair and repeatable? | Versions, evidence and the human decision |

## Scope

**First release:** two simulated motor datasets, a Neo4j graph, four signals, a claim ranking, evidence packs, three report types with automatic checks, and an n8n review flow.

**Later:** matching one person across messy names, phones and addresses; staged-accident rings; a Databricks version.

**Out of scope:** deciding that a claim is fraudulent, rejecting claims automatically, real people's data, and live use.

## Data

Made with [iFraudSimulator](https://github.com/BavoDC/iFraudSimulator) 0.1.1, fixed to one exact version and run in Docker. It was written by researchers at KU Leuven and is described in [their paper](https://arxiv.org/abs/2308.11659).

| Item | Development pair (seed 46) | Sealed final pair (seed 49) |
| --- | --- | --- |
| Policyholders simulated | 10,000 | 10,000 |
| Claims | 7,318 | 7,364 |
| Claim-to-party links | 31,010 | 31,166 |
| Target fraud rate | 5% | 5% |
| Fraud in the network dataset | 359 (4.9%) | Not looked at |
| Fraud in the no-network dataset | 367 (5.0%) | Not looked at |

The final pair replaces the 20% held-out split. A separate dataset is a cleaner sealed exam, because claims in one dataset are linked to each other and cannot be fully separated.

### Graph

| From | Relationship | To |
| --- | --- | --- |
| `Policyholder` | `MADE` | `Claim` |
| `Claim` | `REPAIRED_AT` | `Garage` |
| `Claim` | `ARRANGED_BY` | `Broker` |
| `Claim` | `INVOLVES` | `Person` |

- Every node type has a uniqueness rule on its ID. Every node and relationship carries `source_file` and `load_id`.
- A claim with no broker stays without one. Never create a shared "Missing" broker.
- Both datasets in a pair have the same claims and links, so one graph serves both.
- Policyholders are identified by ID, not name. The simulator treats two people with the same name as one, and we do not copy that mistake.
- Reports show IDs only. Invented names could match real people.

### Columns that must never reach a signal or the graph

These contain the answer or were calculated from it: `Fraud`, `Criminal`, `ExpertJudgement`, `fraudScore`, and every `n1` and `n2` column. They are saved separately in `data/labels/`. `Lambda` and `RateNrContracts` are the simulator's internal settings and are dropped.

### Known limits

- **The network effect is planted.** Finding it proves the method works, not that graphs catch real fraud.
- **Garages, brokers and other people are assigned at random.** There are no organised rings.
- **There are no calendar dates.** Claims cannot be put in order across policyholders, so "already confirmed" is simulated by hiding part of the answers.
- **There are no phones, addresses, bank accounts or vehicle IDs.**
- **The simulator can fail silently.** With some seeds it wipes every broker, and our script stops if that happens. With others it gives up with an error. Seeds were chosen only because the simulator ran correctly, never on fraud results.
- **The simulator's code is GPL-3.** We run it but do not copy its code into this repository.

## Signals

Each gives a score, its evidence and a plain reason. Settings live in YAML.

| ID | Signal | Uses the graph? | What it looks for | Innocent explanation to show |
| --- | --- | --- | --- | --- |
| S1 | Links to confirmed fraud | Yes | A high share of connected claims already confirmed as fraud | A busy garage or broker is linked to many claims |
| S2 | Unusual connections | Yes | Far more or fewer connected claims than usual | A popular garage, or a simple accident |
| S3 | Repeat claims | No | Another claim on the same policy within a year | Bad luck or a high-mileage driver |
| S4 | High claim for the car | No | Claims that are large compared with the car's value | An older car with costly repairs |

**The rule on neighbours' answers changes.** The old spec banned using a neighbour's fraud label. S1 may use one, but **only** from training claims, as an insurer would use past confirmed cases. A claim's own answer, and any test claim's answer, must never be used. Results are always shown with and without S1.

**Age and gender are left out of the ranking.** The simulator does make younger policyholders more likely to commit fraud, so this costs some accuracy. We accept that, because flagging people by age or gender is hard to justify.

## Requirements

| ID | The system must | Accepted when |
| --- | --- | --- |
| F1 | Load and check the files | Counts match, and rejected rows are listed with reasons |
| F2 | Build the graph repeatably | Loading twice creates no duplicates |
| F3 | Calculate S1 to S4 | Each passes tests on small hand-checked examples |
| F4 | Rank claims for review | The same data and settings give the same order |
| F5 | Create a locked evidence pack per flagged claim | Any change creates a new version |
| F6 | Generate three report types from one pack | Every shared figure matches |
| F7 | Reject unsupported wording | Uncited sentences, unknown IDs and changed numbers are blocked |
| F8 | Still produce a report if the LLM fails | Evidence appears with a summary worded by code, which says so, or a "summary unavailable" note if the LLM was switched off (decision 60) |
| F9 | Route reports for human review in n8n | Confirm, dismiss and request-more-information all work |
| F10 | Record every run and decision | A past flag can be reproduced |

Human decisions are stored in their own table, never inside a locked pack.

## Rules that always apply

- The system flags potential fraud. Never write "fraudulent" or "guilty" about a claim or person in a report. A confirmed case used by S1 is described as "confirmed in the simulated data".
- Code computes every number. The LLM only words facts from a locked pack, and every sentence cites an evidence ID.
- "Nothing found" and "could not check" are shown differently.
- Data values and LLM output are escaped before display. Secrets and generated data never enter Git, except the two small demo files in `data/sample/` (decision 41).

## Technology

Unchanged: Python, pandas, scikit-learn, Neo4j, PostgreSQL, FastAPI, Pydantic, Jinja2, n8n, Docker Compose, uv, pytest, Ruff and GitHub Actions. **New:** R, used only inside a Docker container to make the data, and Ollama, which runs the LLM on the owner's computer (decision 44).

## Evaluation

**RQ1.** Compare on identical practice tests, for both datasets:

1. Claim amount only
2. Claim details, with S3 and S4
3. Claim details plus connections, without confirmed cases (S2)
4. Claim details plus connections and confirmed cases (S1 and S2)

Use five groups, repeated 10 times, and keep all of a policyholder's claims in the same group. Report PR-AUC, ROC-AUC and fraud found in the top 10%, with the spread. Open the final pair once, in stage 8.

**RQ2.** Check at least 100 generated sentences by hand across at least 20 reports.

**RQ3.** Ask 5 to 8 people to judge cases using a tailored report and a generic one. This gives usability insight, not statistical proof.

## Hoped-for outcomes

| Outcome | Target |
| --- | --- |
| Connections help when the effect is planted | Meets the stage 2 rule, and again on the final pair |
| Connections do not help when it is not | Meets the stage 2 rule, and again on the final pair |
| Figures are trustworthy | No wrong numbers or unknown evidence IDs |
| Wording is trustworthy | At least 95% of checked sentences fully supported |
| Results are repeatable | Same inputs, same ranking and evidence pack |
| Easy to inspect | A new user can run a small demo from the README |

A poor result is reported as clearly as a good one.

## Sources

- [iFraudSimulator](https://github.com/BavoDC/iFraudSimulator) and [Campo and Antonio, An engine to simulate insurance fraud network data](https://arxiv.org/abs/2308.11659)
- Rollinson, M. (2026), *Beyond the Camera Trap*: reporting design and hallucination findings
