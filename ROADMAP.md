# Roadmap

Status: **approved 18 December 2026.** `SPEC.md` is the source of truth, and `docs/decision-log.md` records agreed changes to it.

## Time plan

Target: 31 December 2026, at 2 hours a day. From 19 December that is 13 sessions, or 26 hours.

The hours below are guesses at **your** time for running, reading, learning and deciding. They assume Claude Code writes the code. Adjust them after stage 1.

| Stage | Hours | Running total | Planned sessions |
| --- | --- | --- | --- |
| 1. Set up the repository **[MIN]** | 3 | 3 | 1 to 2 |
| 2. Check the data and baseline **[MIN]** | 6 | 9 | 2 to 5 |
| 3. Build the graph **[MIN]** | 3 | 12 | 5 to 6 |
| 4. Signals and ranking **[MIN]** | 6 | 18 | 7 to 9 |
| 5. Lock the evidence **[MIN]** | 3 | 21 | 10 to 11 |
| 6, first part: investigator report without an LLM **[MIN]** | 2 | 23 | 11 to 12 |
| 8, one task brought forward: README and demo **[MIN]** | 1 | 24 | 12 |
| **Smallest version to show an employer** | **24** | | **12 sessions** |
| Rest of 6: other reports, checks, LLM | 4 | 28 | January |
| 7. Connect n8n | 4 | 32 | January |
| Rest of 8: held-out test, sentence checks, reader test | 5 | 37 | January |

- The smallest version leaves one spare session before the deadline. With two days off, it finishes 2 hours short.
- **If time runs short:** stop after stage 4 (18 hours) and publish the README with the results. An honest test of whether the graph helps is worth showing without reports.
- The smallest version must say that the held-out test, LLM wording and n8n are not done yet.
- The README task is the one exception to finishing each stage before starting the next.

**[MIN]** marks work in the smallest version. Commands for later stages are planned names and do not exist yet.

## Already done and checked

- [x] Folder structure, package files and starter documents
- [x] `.gitignore` tested against `.env`, data, downloads and reports
- [x] `docker-compose.yml` settings are valid
- [x] The Python package builds (packages have not been installed)
- [x] Four training files checked against the spec: see `docs/data-notes.md`

## Waiting on you

| Needed | Blocks |
| --- | --- |
| Approval to commit and push | 1.3 |
| LLM provider, monthly limit and key | 6.4 |
| 5 to 8 readers | 8.4 |

---

## Stage 1: set up the repository [MIN] (3 hours)

**Goal:** one command starts the databases and one runs the tests.
**You can demonstrate:** both databases healthy, tests passing locally and on GitHub.

- [x] **1.1 Start the databases (1 h).** Remove or stop the old containers, if approved. Start Neo4j and Postgres, then open the Neo4j browser.
  - Files: `docker-compose.yml`, `.env`
  - Depends on: your `.env` and your decision on the old databases
  - Done when: `docker compose ps` shows both as healthy
- [x] **1.2 Python environment, settings and first tests (1 h).** Install packages, add the first YAML settings (random seed, held-out share) and connect to both databases. Adds the official Neo4j and Postgres drivers and PyYAML.
  - Files: `pyproject.toml`, `uv.lock`, `config/settings.yaml`, `src/fraudai/settings.py`, `tests/unit/`, `tests/integration/`
  - Depends on: 1.1
  - Done when: `uv run pytest` passes
- [x] **1.3 GitHub checks, first commit and learning page (1 h).** Review the files to be committed, then commit and push after approval.
  - Files: `.github/workflows/ci.yml`, `CLAUDE.md` (commands), `docs/learning/stage-1.md`
  - Depends on: 1.2
  - Done when: the GitHub checks pass

**Tests:** database ports open only to this computer; settings load; a bad setting is refused; both databases answer; Git ignores data and `.env`.

**Pass/fail check:** `docker compose up -d --wait` then `uv run pytest` both succeed.

**Be able to explain:** image, container and volume; why versions are pinned; what a passing GitHub check does and does not prove.

---

## Stage 2: check the data and baseline [MIN] (6 hours), go/no-go

**Goal:** find out whether connections between providers add anything beyond billing volume, before building a graph.
**You can demonstrate:** a baseline score, and a decision based on a rule written in advance.

- [x] **2.1 Loader and validation (1 h) [F1].** Read the files and list rejected rows with reasons. Includes a labels guard: only split and evaluation code may open the labels file.
  - Files: `src/fraudai/ingest/load.py`, `tests/unit/test_load.py`
  - Depends on: stage 1
  - Done when: row counts match `docs/data-notes.md`, and planted bad rows are rejected with the right reason
- [x] **2.2 Split the providers (1 h).** Set aside 20%, keeping the label balance and printing nothing about labels. Fix the repeated five-fold splits for everyone else. Adds scikit-learn.
  - Files: `src/fraudai/ranking/split.py`, `data/labels/split.csv`, `tests/unit/test_split.py`
  - Depends on: 2.1
  - Done when: the same seed gives the same split, and no provider is in two groups
- [x] **2.3 Profile sharing without labels (1 h).** Measure shared patients and physicians, possible repeat claims, and how much sharing is within one county.
  - Files: `src/fraudai/ingest/profile.py`, `docs/data-notes.md`
  - Depends on: 2.1
  - Done when: the results are written up in plain English
- [x] **2.4 Size groups and billing baseline (1 h).** Sort the non-held-out providers into five equal groups by claim count. Merge neighbouring groups until each has at least 30 labelled providers. Fix the groups, then score total reimbursement.
  - Files: `src/fraudai/ranking/baseline.py`, `config/settings.yaml`, `tests/unit/test_baseline.py`
  - Depends on: 2.2
  - Done when: PR-AUC, ROC-AUC and the top-10% count are recorded, with their spread, overall and by size group
- [ ] **2.5 Quick sharing test (1 h) [early S2, S3].** Calculate simple sharing measures in pandas on all the claims. Compare volume only with volume plus sharing, on the same splits.
  - Files: `src/fraudai/ranking/quick_sharing.py`, `tests/unit/test_quick_sharing.py`
  - Depends on: 2.3, 2.4
  - Done when: both results are recorded for each size group
- [ ] **2.6 Make the decision (1 h).** Apply the rule, record the outcome and write the learning page.
  - Files: `docs/decision-log.md`, `docs/learning/stage-2.md`
  - Depends on: 2.5
  - Done when: you have chosen continue, change direction or stop

**Tests:** planted bad rows; same seed, same split; no provider in two groups; held-out providers cannot reach the baseline; signal code cannot open the labels; sharing counts match a hand-worked example.

**Decision rule.** Approved on 18 December 2026, before any result was seen. Do not change it afterwards. "Gain" means the rise in PR-AUC from adding sharing, averaged over the size groups. It is measured over 10 repeats of five-fold cross-validation.

| Outcome | Result | What happens next |
| --- | --- | --- |
| **Continue** | The gain is above zero in at least 8 of 10 repeats, and at least 5% of providers share more than their size predicts | Stage 3 as planned |
| **Change direction** | At least 5% of providers share more than expected, but the gain test fails | Keep the graph as a way to show evidence, not as a better detector. Report the negative result for RQ1 |
| **Stop and rethink** | Fewer than 5% share more than expected, **or** billing alone scores below 0.60 ROC-AUC | Check for mistakes first. If it holds, do not build the graph. Discuss a new dataset or question |

A billing score near the preprint's 0.938 ROC-AUC suggests our method is sound. One below 0.60 would suggest a fault.

**Pass/fail check:** `uv run pytest` passes, and `docs/decision-log.md` holds the results, the rule and your decision.

**Be able to explain:** why a held-out set is opened once; why PR-AUC suits rare cases; why size could fool us; what cross-validation does.

---

## Stage 3: build the graph [MIN] (3 hours)

**Goal:** load the claims into Neo4j safely and repeatably.
**You can demonstrate:** clicking from a provider to its claims, patients and other providers.

- [ ] **3.1 First Cypher and constraints (1 h) [F2].** Learn nodes, relationships, `MATCH` and `MERGE` on a tiny invented example.
  - Files: `cypher/constraints.cypher`, `tests/fixtures/`
  - Depends on: "continue" or "change direction" in stage 2
  - Done when: a duplicate ID is refused
- [ ] **3.2 Load everything in batches (1 h) [F1, F2].** Try 200 whole providers first, then the full data. Add `source_file` and `load_id` throughout, and keep procedure codes on the claim.
  - Files: `src/fraudai/graph/load.py`, `cypher/load_*.cypher`
  - Depends on: 3.1, 2.1
  - Done when: the full load finishes
- [ ] **3.3 Check the graph (1 h) [F2].** Compare counts with the files, load again, and write the learning page.
  - Files: `src/fraudai/graph/checks.py`, `tests/integration/test_graph.py`, `docs/learning/stage-3.md`
  - Depends on: 3.2
  - Done when: the counts are the same after both loads

**Tests:** loading twice adds nothing; no "Missing" or `NA` physician; `PotentialFraud` appears nowhere; every item has a source and load ID.

**Pass/fail check:** `uv run pytest tests/integration/test_graph.py` shows the counts match the files.

**Be able to explain:** why a graph suits this question; `MERGE` and `CREATE`; why one shared "Missing" doctor would create false links.

---

## Stage 4: signals and ranking [MIN] (6 hours)

**Goal:** calculate the signals and give a fair answer to RQ1.
**You can demonstrate:** a ranked list, the claims behind each flag, and a table comparing the versions.

Each signal returns a score, its evidence and a plain reason. Each is tested on a suspicious case, an innocent lookalike and a "could not check" case.

- [ ] **4.1 S5 billing outlier (1 h) [F3].** Files: `signals/s5_billing.py`. Depends on: 2.1. Done when: hand-checked examples pass.
- [ ] **4.2 S2 unusual patient sharing (1 h) [F3].** Files: `signals/s2_sharing.py`, `cypher/s2_sharing.cypher`. Depends on: stage 3. Done when: examples pass, including a same-county lookalike.
- [ ] **4.3 S3 physician bridges (1 h) [F3].** Files: `signals/s3_bridges.py`, `cypher/s3_bridges.cypher`. Depends on: stage 3. Done when: examples pass, and blank physicians create no links.
- [ ] **4.4 S1 near-duplicates and S4 claims after death (1 h) [F3].** Files: `signals/s1_duplicates.py`, `signals/s4_after_death.py`. Depends on: stage 3. Done when: examples pass, and S4 separates "nothing found" from "could not check".
- [ ] **4.5 Ranking and comparison (2 h) [F4].** Compare the four versions in the spec, plus S2 and S3 alone, overall and by size group. Score each provider with a model that did not train on it. Files: `ranking/model.py`, `ranking/compare.py`, `docs/model-document.md`, `docs/learning/stage-4.md`. Depends on: 4.1 to 4.4. Done when: results and their spread are recorded, good or bad.

Paths starting `signals/` and `ranking/` are inside `src/fraudai/`.

**Tests:** the signal examples; the same inputs give the same order; signals cannot read labels; held-out providers are never used for training or scored against labels.

**Pass/fail check:** `uv run python -m fraudai.ranking.compare` writes the comparison table, and gives the same result twice.

**Be able to explain:** one signal in full, including who it could wrongly flag; why S2 and S3 are the fair test of the graph; what the result does not prove.

---

## Stage 5: lock the evidence [MIN] (3 hours)

**Goal:** freeze the facts behind each flag so they cannot quietly change.
**You can demonstrate:** recreating an old flag exactly.

- [ ] **5.1 Evidence-pack format and lock (2 h) [F5].** Strict format using Pydantic, with a fingerprint (hash) of the contents. A changed pack gets a new version. Files: `evidence/pack.py`. Depends on: stage 4. Done when: bad packs are refused, and a change creates v2 while v1 stays the same.
- [ ] **5.2 Store packs and runs (1 h) [F10].** Files: `audit/store.py`, `audit/schema.sql`, `docs/learning/stage-5.md`. Depends on: 5.1. Done when: a past flag is rebuilt from the log. Human decisions get their own table in stage 7.

**Tests:** changed pack, new version; rebuilt pack has the same fingerprint; "nothing found" and "could not check" stay different.

**Pass/fail check:** `uv run pytest tests/integration/test_reproduce.py` rebuilds one stored pack exactly.

**Be able to explain:** what a hash is; why the decision sits outside the pack; what an auditor needs.

---

## Stage 6: generate the reports (6 hours; the first 2 are [MIN])

**Goal:** turn one pack into three reports without letting wording change a fact.
**You can demonstrate:** planting a false sentence and watching it be blocked.

- [ ] **6.1 Investigator report without an LLM (2 h) [MIN] [F6, F8].** Files: `templates/investigator.html`, `reports/render.py`. Depends on: stage 5. Done when: the report shows reasons, claims, innocent explanations, gaps and "summary unavailable".
- [ ] **6.2 Handler and auditor reports (1 h) [F6].** Files: `templates/handler.html`, `templates/auditor.html`. Depends on: 6.1. Done when: shared figures match in all three.
- [ ] **6.3 Wording checker (2 h) [F7].** Files: `reports/check.py`. Depends on: 6.1. Done when: uncited sentences, unknown IDs, changed numbers and banned words are all blocked.
- [ ] **6.4 Add the LLM (1 h) [F7, F8].** Files: `reports/llm.py`, `docs/learning/stage-6.md`. Depends on: 6.3, your provider, limit and key. Done when: checked wording appears, and switching the LLM off still gives a report. Also choose a PDF converter.

**Tests:** deliberately wrong text; LLM failure; unsafe text is escaped; figures match across reports.

**Pass/fail check:** `uv run pytest tests/unit/test_report_check.py` blocks every planted error.

**Be able to explain:** why the LLM only words facts; what a citation check cannot catch.

---

## Stage 7: connect n8n (4 hours)

**Goal:** pass a case to a person and record their decision.
**You can demonstrate:** one case going from data to decision.

- [ ] **7.1 Small API (1 h) [F9].** Files: `src/fraudai/api/main.py`. Depends on: stage 6. Done when: a run can be started and a report fetched.
- [ ] **7.2 Learn and start n8n (1 h).** Files: `docker-compose.yml`. Depends on: 7.1. Done when: n8n can call the API.
- [ ] **7.3 Review and decision flow (2 h) [F9, F10].** Files: `n8n/workflows/review.json`, `audit/decisions.py`, `docs/learning/stage-7.md`. Depends on: 7.2, 5.2. Done when: confirm, dismiss and request-more-information are all recorded.

**Tests:** each decision is stored; an unknown decision is refused; the same decision sent twice is stored once.

**Pass/fail check:** the audit log shows one case from start to decision.

**Be able to explain:** why n8n holds no fraud logic; what happens if a step fails.

---

## Stage 8: evaluate and publish (6 hours; the first hour is [MIN])

**Goal:** record every result honestly and make the project easy to try.
**You can demonstrate:** a five-minute walk from data to decision.

- [ ] **8.1 README and one-command demo (1 h) [MIN].** Files: `README.md`, `data/sample/`. Depends on: 6.1. Done when: the demo runs from a fresh copy. The licence (CC0) allows a small real sample, so choose whole providers, none from the held-out set, and leave out the fraud labels.
- [ ] **8.2 Open the held-out set once (1 h) [F4].** Files: `ranking/final_test.py`, `docs/model-document.md`. Depends on: every signal and setting being frozen. Done when: the result is recorded, whatever it is.
- [ ] **8.3 Check 100 sentences by hand (2 h) [F7].** Files: `docs/results.md`. Depends on: 6.4. Done when: at least 100 sentences in 20 reports are marked.
- [ ] **8.4 Reader test and final write-up (2 h, plus the readers' time).** Files: `docs/results.md`, `docs/dpia-mock.md`, `docs/learning/stage-8.md`. Depends on: stage 6 and 5 to 8 readers. Done when: decisions, times, confidence and reasons are recorded without names.

**Tests:** the demo runs in GitHub checks; the final test refuses to run twice without a recorded reason.

**Pass/fail check:** `docs/results.md` has a result for every outcome in the spec, good or bad.

**Be able to explain:** your headline result, its biggest weakness and what you would do next.

---

## Coverage

| ID | What it is | Tasks |
| --- | --- | --- |
| F1 | Load and validate | 2.1, 3.2 |
| F2 | Repeatable graph | 3.1, 3.2, 3.3 |
| F3 | Calculate S1 to S5 | 4.1, 4.2, 4.3, 4.4 |
| F4 | Rank providers | 4.5, 8.2 |
| F5 | Locked evidence pack | 5.1 |
| F6 | Three matching reports | 6.1, 6.2 |
| F7 | Reject unsupported wording | 6.3, 6.4, 8.3 |
| F8 | Report without an LLM | 6.1, 6.4 |
| F9 | Human review in n8n | 7.1, 7.3 |
| F10 | Record runs and decisions | 5.2, 7.3 |
| S1 | Near-duplicate claims | 4.4 |
| S2 | Unusual patient sharing | 2.5, 4.2 |
| S3 | Physician bridges | 2.5, 4.3 |
| S4 | Claims after death | 4.4 |
| S5 | Billing outlier | 4.1 |

## Choices about the data

- **S4 (approved):** the data contains no claims after a recorded death. Build it as a small check, test it on invented examples and report "nothing found". Leave it out of the model, because it is the same for every provider.
- **Area for S2 (approved with the roadmap):** use patient state and county, which the spec does not mention, to test the "same area" explanation.

## Later

Not part of the first release. Start only when the healthcare version is finished.

- Motor insurance version using iFraudSimulator
- Matching one person across messy names, phones and addresses
- Databricks version of the data pipeline
