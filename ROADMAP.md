# Roadmap

Status: **approved 18 December 2026**, including the stage 2 decision rule. `SPEC.md` is the source of truth, and `docs/decision-log.md` records agreed changes.

## Where we are

Updated 23 December 2026, after stage 9 and the rehearsal for going public.

- **Done:** stage 1, the healthcare study (a negative result, now finished), stage 2 (the owner decided to continue, as the rule said), stages 3 to 9. Task 8.3 was done by the assistant, and RQ3 in task 8.4 was designed but not run: see below. Stage 8's pass check is met: `docs/results.md` has a result for every hoped-for outcome in SPEC.md. Task 8.1 completed the smallest version to show an employer. The stage 6 questions have been asked and answered.
- **Next:** no stage is planned. The open items below can be done in any order. Stage 9's pass check is met on a fresh copy, but whether a recruiter gets through the tour in five minutes needs someone other than the owner, and is open.
- **Still open:** the three stage 8 questions for the owner, from `docs/learning/stage-8.md`, skipped at the owner's choice. RQ3, the reader test. It was designed but not run, at the owner's choice (decision 53). The pages and sheets are ready, so it can be run later as decision 51 or 52 describes. Also still open: the hand check of 100 sentences that SPEC.md asks for. Task 8.3 was marked by the assistant at the owner's choice (decision 50): 98 of 101 supported. The owner's sheet, `output/sentence_check/sheet.csv`, is still empty, and can be filled in and scored later with `sentence_check score`.
- **Going public (decision 55):** the documents are ready, and a full run on a fresh copy from GitHub passed on 23 December 2026: the data matched its checksums, the comparison and sample packs were identical, all 405 tests passed, and a decision was saved through n8n. The README's n8n steps were fixed after it. GitHub's checks were green on `60d1254`, and the owner made the repository public on 23 December 2026 as `fraudgraph_automated_workflow`.
- **Report quality audit (decision 59), 24 December 2026:** not a stage. It tightened the wording checker, added a verification log, three report sections and `reports/evaluate.py`. Results are in `docs/report-quality-audit.md`. Since decision 60, a summary worded by code steps in if the LLM fails. The example reports, pictures and demo video were remade (decisions 61 to 63), and the README plays the new video. Merged into `main` on 25 December 2026. Open: the planted-error mark is not met.
- **GitHub checks:** commits `81e42d2` and `9bdbe02` failed, because a test expected the wrong answer from an empty database. The owner confirmed that the fix, `dd33552`, passed.
- **Opened once:** the final pair (seed 49), on 22 December 2026. The rule was met again, with a smaller gain: see `docs/model-document.md`. Its record, `data/processed/final_test.csv`, must be kept. `final_test run` refuses to run again.

**Things the next tasks must allow for**

- A few policyholders share a name, so the loader identifies them by `IDPH`. Column notes are in `docs/data-notes.md`.
- The graph holds the development pair only. The final pair reuses the same claim IDs, so stage 8 must use a separate or emptied graph.
- For timing, use `ClaimDate`, not `ClaimAgeOrig`. `NClaims` includes later claims, so it is left out.
- Practice tests must keep each `IDPH` in one group and keep the fraud balance even.
- S1 must use answers from training claims only, and must leave out a training claim's own answer.
- The simulator plants its effect through connections two steps away: claims that share a garage, broker, policyholder or other person.
- Most claims on the review list have no signal flagged, because the ranking also uses claim details. Evidence packs also hold the model's main reasons, and the reports must show them.
- Runs 1 and 2 are saved in Postgres from commit `4b624b9`. Installing Jinja2 changed `uv.lock`, so they can only be rebuilt from that commit.
- Runs 104 and 105 are saved from commit `81e42d2`, with the same 294 packs. Both were rebuilt exactly. Run 104 holds the stage 7 proof: decisions D2 (confirm), D3 (dismiss) and D4 (request more information), with notes marked "Practice". Use these runs from now on. Task 8.2 adds ranking code, so they rebuild only from commits `9bdbe02` to `dd33552`.
- Runs 21 and 22 are saved from commit `3452916`, with the same packs. Task 7.1 changed `uv.lock` and added code, so they can only be rebuilt from commits `3452916` to `4ef7977`. Reports can still be made from them. The numbers jump because tests use up run numbers.
- Keep new report code in `src/fraudai/reports`. A change to the rest of `src`, such as `audit/store.py`, stops saved runs from being rebuilt by the newest code. Task 8.2 will do this to the new pair too.
- The checker cannot judge meaning. A known miss is written down as a test: a false sentence with a real ID. Look for this in task 8.3.
- LLM settings are in `reports/llm.py`, not `config/settings.yaml`, because changing the settings code would stop earlier runs from being rebuilt.
- Summaries are accurate but add little to the supplied wording, and are not saved in Postgres. Since decision 59 every attempt is logged in `output/verification/log.jsonl`. The reader test asks about this, but was not run (decision 53).
- n8n 3.6.8 runs in Docker, on its own network, and is open only to this computer. Its image is 2 GB, kept with Docker's files on E:. The owner's practice workflow, `Practise : Fetch a Report`, is not in Git. Start the API before using it, or n8n shows a refused connection.
- Saving a decision needs `REVIEW_API_KEY`. Reading reports needs no key. The review form shows reports without an LLM summary, so there is no unsaved summary to record.
- Decisions are permanent. Run 21 holds practice decision D1, made while testing the form.
- The review form has no login of its own. That is acceptable while n8n is open only to this computer and the form is not published. Before publishing or sharing it, add a Basic Auth login to the "Choose a claim" step and take the initials from that login.
- Code in `src/fraudai/api` and `audit/decisions.py` can no longer stop a run being rebuilt, because it cannot change a pack.
- The demo makes investigator reports only, because its sample has no run record.
- The demo has no "could not check" example, because none of the 294 saved packs has one.
- The reader pages were made once, from commit `88ce1af`, with frozen summaries. `reader_test make` refuses to run again while the answer sheets exist, because they may hold answers. Do not remake the pages during the test.
- The reader pages' titles name the version, "investigator report" or "generic report". The owner chose to keep this, and it is listed as a limit of RQ3.
- The investigator report suggests only one check when no signal is flagged, which is most claims. Some reasons also read oddly, such as more connections lowering a score. The reader test asks about both, but was not run (decision 53).
- Each signal has one fixed innocent explanation, which may not fit the claim. Claim `3120_12` is told that a busy garage has many links, but its garage links it to only 17 claims, when 26 is usual. The wording checker cannot catch this. Since decision 59 the investigator and auditor reports compare the claim's own counts with the busy-garage explanation. The reader test asks about it, but was not run (decision 53). A fix would change the evidence packs, so it would make new versions.

**How we work**

- Commit and push only after the owner approves. `START_PROMPT.md` and `HANDOVER.md` stay on the owner's computer and are never committed.
- The GitHub repository is public. The owner checks the Actions page after each push.
- Run the unit tests, database tests and style checks at the same time to save waiting.

## Time plan

Target: 31 December 2026, at 2 hours a day. From 19 December that is 13 sessions, or 26 hours. The hours are guesses at **your** time for running, reading, learning and deciding.

| Stage | Hours | Running total | Sessions |
| --- | --- | --- | --- |
| 1. Set up the repository | Done | 0 | Done |
| 2. Check the data and baseline **[MIN]** | Done (planned as 5) | 5 | Done |
| 3. Build the graph **[MIN]** | Done (planned as 3) | 8 | Done |
| 4. Signals and ranking **[MIN]** | Done (planned as 4) | 12 | Done |
| 5. Lock the evidence **[MIN]** | Done (planned as 3) | 15 | Done |
| 6, first part: investigator report without an LLM **[MIN]** | Done (planned as 2) | 17 | Done |
| 8, one task brought forward: README and demo **[MIN]** | Done (planned as 1) | 18 | 9 |
| **Smallest version to show an employer** | **18** | | **9 sessions** |
| Rest of 6: other reports, checks, LLM | Done (planned as 4) | 22 | 10 to 11 |
| 7. Connect n8n | 4 | 26 | 12 to 13 |
| Rest of 8: final test, sentence checks, reader test | 5 | 31 | January |
| 9. Guided tour for recruiters | 4 to 5 | 36 | After stage 8 |

- The smallest version leaves four spare sessions. Stages 6 and 7 also fit by 31 December, but only with no days off.
- **If time runs short:** stop after stage 4 (12 hours) and publish the results.
- The README task is the one exception to finishing each stage before starting the next.

## What carries over

| Kept | Changed | Retired |
| --- | --- | --- |
| Databases, settings, GitHub checks, safety tests, scoring code | Loader, practice tests, labels guard | Healthcare loader, profile and sharing test |

The healthcare code is saved under the Git tag `healthcare-study`, then removed from the current version. Its results stay in `docs/model-document.md`. The Kaggle files stay on your computer.

---

## Stage 2: check the data and baseline [MIN] (5 hours), go/no-go

**Goal:** find out whether simple connections help when the effect is planted, and stay quiet when it is not.
**You can demonstrate:** the same method giving opposite, correct answers on two datasets.

- [x] **2.1 Switch the project over (1 h).** Put the approved spec and roadmap in place, update `CLAUDE.md`, tag and retire the healthcare code, and tidy the script that makes the data (already saved in `simulator/`, both pairs already made).
  - Files: `SPEC.md`, `ROADMAP.md`, `CLAUDE.md`, `README.md`, `simulator/`
  - Depends on: approval of the motor plan
  - Done when: one command remakes both pairs, and the files match the trial ones
- [x] **2.2 Loader and answer guard (1 h) [F1].** Load claims and links, list rejected rows, and refuse any file that contains an answer column.
  - Files: `src/fraudai/ingest/load.py`, `tests/unit/test_load.py`, `tests/unit/test_labels_guard.py`
  - Depends on: 2.1
  - Done when: counts match the spec, and planted bad rows and answer columns are caught
- [x] **2.3 Practice tests and baseline (1 h).** Keep each policyholder's claims together. Score claim amount alone and claim details.
  - Files: `src/fraudai/ranking/split.py`, `src/fraudai/ranking/baseline.py`, tests
  - Depends on: 2.2
  - Done when: both baselines are recorded for both datasets, with their spread
- [x] **2.4 Quick connection test (1 h) [early S1, S2].** Add simple connection measures in pandas and compare them with claim details.
  - Files: `src/fraudai/ranking/quick_links.py`, tests
  - Depends on: 2.3
  - Done when: both datasets have a result
- [x] **2.5 Decide (1 h).** Apply the rule and write the learning page, including the healthcare result.
  - Files: `docs/decision-log.md`, `docs/learning/stage-2.md`
  - Depends on: 2.4
  - Done when: you have chosen what happens next

**Tests:** answer columns are refused; no policyholder is in two groups; a test claim's answer cannot change any connection measure; a claim's own answer cannot change its own measure; counts match a hand-worked example.

**Decision rule.** Approved on 18 December 2026, before any result was seen. Do not change it. "Gain" is the rise in PR-AUC from adding connections, including confirmed cases, to claim details. It is averaged over 10 repeats.

| Outcome | Network dataset | No-network dataset | What happens next |
| --- | --- | --- | --- |
| **Continue** | Gain of at least 0.03, and above zero in at least 8 of 10 repeats | Average gain below 0.01 | Stage 3 |
| **Find the fault** | Any result | Average gain of 0.01 or more | Answers are probably leaking. Fix that before anything else |
| **Stop and rethink** | Gain smaller than that | Average gain below 0.01 | The method misses a planted effect. Check for mistakes, then decide |

**Pass/fail check:** `uv run pytest` passes, and the decision log holds the rule, the results and your decision.

**Be able to explain:** why we test where the answer is "nothing"; what a planted effect can and cannot prove; how a neighbour's answer could leak.

---

## Stage 3: build the graph [MIN] (3 hours)

**Goal:** load the claims and links into Neo4j safely and repeatably.
**You can demonstrate:** clicking from a claim to its garage, and on to connected claims.

- [x] **3.1 First Cypher and constraints (1 h) [F2].** Files: `cypher/constraints.cypher`, `src/fraudai/graph/load.py`, `tests/integration/test_graph.py`. Depends on: stage 2. Done when: a duplicate ID is refused.
- [x] **3.2 Load the graph (1 h) [F1, F2].** Files: `src/fraudai/graph/load.py`, `cypher/load_*.cypher`. Depends on: 3.1. Done when: everything loads with `source_file` and `load_id`.
- [x] **3.3 Check the graph (1 h) [F2].** Files: `src/fraudai/graph/checks.py`, `tests/integration/test_graph.py`, `docs/learning/stage-3.md`. Depends on: 3.2. Done when: counts match the files, and loading again changes nothing.

**Tests:** loading twice adds nothing; no "Missing" broker; no answer column anywhere in the graph.

**Pass/fail check:** `uv run pytest tests/integration/test_graph.py` passes.

**Be able to explain:** nodes and relationships; `MERGE` and `CREATE`; why a shared "Missing" broker would be wrong.

---

## Stage 4: signals and ranking [MIN] (4 hours)

**Goal:** give a fair answer to RQ1.
**You can demonstrate:** a ranked list, and the connections behind each flag.

- [x] **4.1 S1 links to confirmed fraud (1 h) [F3].** Files: `signals/s1_confirmed.py`, `cypher/s1_confirmed.cypher`. Depends on: stage 3. Done when: examples pass, and test answers cannot reach it.
- [x] **4.2 S2 unusual connections (1 h) [F3].** Files: `signals/s2_connections.py`, `cypher/s2_connections.cypher`. Depends on: stage 3. Done when: examples pass, including a busy-garage lookalike.
- [x] **4.3 S3 repeat claims and S4 high claim for the car (1 h) [F3].** Files: `signals/s3_repeat.py`, `signals/s4_amount.py`. Depends on: 2.2. Done when: examples pass.
- [x] **4.4 Ranking and comparison (1 h) [F4].** Files: `ranking/model.py`, `ranking/compare.py`, `docs/model-document.md`, `docs/learning/stage-4.md`. Depends on: 4.1 to 4.3. Done when: all four versions are recorded for both datasets, good or bad.

Paths starting `signals/` and `ranking/` are inside `src/fraudai/`.

**Tests:** a suspicious case, an innocent lookalike and a "could not check" case for each signal; the same inputs give the same order; Cypher results match the pandas results from stage 2.

**Pass/fail check:** `uv run python -m fraudai.ranking.compare` writes the same table twice.

**Be able to explain:** one signal in full, including who it could wrongly flag; why age and gender are left out.

---

## Stage 5: lock the evidence [MIN] (3 hours)

**Goal:** freeze the facts behind each flag.
**You can demonstrate:** recreating an old flag exactly.

- [x] **5.1 Evidence-pack format and lock (2 h) [F5].** Files: `evidence/pack.py`. Depends on: stage 4. Done when: a change creates version 2 and leaves version 1 alone.
- [x] **5.2 Store packs and runs (1 h) [F10].** Files: `audit/store.py`, `audit/schema.sql`, `docs/learning/stage-5.md`. Depends on: 5.1. Done when: a past flag is rebuilt from the log.

**Pass/fail check:** `uv run pytest tests/integration/test_reproduce.py` rebuilds one stored pack exactly.

**Be able to explain:** what a hash is; why decisions sit outside the pack.

---

## Stage 6: generate the reports (6 hours; the first 2 are [MIN])

**Goal:** turn one pack into three reports without letting wording change a fact.
**You can demonstrate:** planting a false sentence and watching it be blocked.

- [x] **6.1 Investigator report without an LLM (2 h) [MIN] [F6, F8].** Files: `templates/investigator.html`, `reports/render.py`. Depends on: stage 5. Done when: it shows reasons, connections, innocent explanations, gaps and "summary unavailable".
- [x] **6.2 Handler and auditor reports (1 h) [F6].** Files: `templates/handler.html`, `templates/auditor.html`, `reports/render.py`. Depends on: 6.1. Done when: shared figures match.
- [x] **6.3 Wording checker (2 h) [F7].** Files: `reports/check.py`. Depends on: 6.1. Done when: every planted error is blocked.
- [x] **6.4 Add the LLM (1 h) [F7, F8].** Files: `reports/llm.py`, `docs/learning/stage-6.md`. Depends on: 6.3, and Ollama. Done when: switching it off still gives a report.

**Pass/fail check:** `uv run pytest tests/unit/test_report_check.py` blocks every planted error.

**Be able to explain:** why the LLM only words facts; what a citation check cannot catch.

---

## Stage 7: connect n8n (4 hours)

**Goal:** pass a case to a person and record the decision.
**You can demonstrate:** one case going from data to decision.

- [x] **7.1 Small API (1 h) [F9].** Files: `api/main.py`. Depends on: stage 6. Done when: a report can be fetched.
- [x] **7.2 Learn and start n8n (1 h).** Files: `docker-compose.yml`. Depends on: 7.1. Done when: n8n can call the API.
- [x] **7.3 Review and decision flow (2 h) [F9, F10].** Files: `n8n/workflows/review.json`, `audit/decisions.py`, `docs/learning/stage-7.md`. Depends on: 7.2, 5.2. Done when: all three decisions are recorded, and sending one twice stores it once.

**Pass/fail check:** the audit log shows one case from start to decision.

**Be able to explain:** why n8n holds no fraud logic.

---

## Stage 8: evaluate and publish (6 hours; the first hour is [MIN])

**Goal:** record every result honestly and make the project easy to try.
**You can demonstrate:** a five-minute walk from data to decision.

- [x] **8.1 README and one-command demo (1 h) [MIN].** Files: `README.md`, `data/sample/`, `src/fraudai/reports/demo.py`. Depends on: 6.1. Done when: the demo runs from a fresh copy. It must say the data is simulated.
- [x] **8.2 Open the final pair once (1 h) [F4].** Files: `ranking/final_test.py`, `docs/model-document.md`. Depends on: every signal and setting being frozen. Done when: the result is recorded, whatever it is.
- [x] **8.3 Check 100 sentences by hand (2 h) [F7].** Files: `docs/results.md`. Depends on: 6.4. Done by the assistant, not by hand, at the owner's choice (decision 50). The hand check is still open.
- [x] **8.4 Reader test and write-up (2 h, plus readers' time).** Files: `docs/results.md`, `docs/dpia-mock.md`, `docs/learning/stage-8.md`, `src/fraudai/reports/reader_test.py`, `templates/generic.html`. Depends on: 5 to 8 readers. RQ3 was not run (decision 53).

**Pass/fail check:** `docs/results.md` has a result for every outcome in the spec.

**Be able to explain:** your headline result, its biggest weakness and what you would do next.

---

## Stage 9: a guided tour for recruiters (4 to 5 hours)

**Goal:** let someone with no tools see the whole system, from the simulator to a person's decision, in about five minutes.
**You can demonstrate:** one command opening a tour in the browser, and the same folder working from a zip.

Agreed in decision 54. The tour only shows the system: it adds no fraud logic, and its code lives in `src/fraudai/reports`.

- [x] **9.1 Sample files (1 h).** Add run 104's record and a summary of counts and final results to `data/sample/`, with the code that makes them. Files: `data/sample/`, `src/fraudai/reports/tour.py`, `src/fraudai/ranking/summary.py`. Depends on: decision 54. Done when: the files are made by code, hold totals only, and a test checks that no claim's answer is in them.
- [x] **9.2 Steps 1 to 5 (1 h).** Start, making the data, loading it (live: an answer column refused, names replaced by codes, a drawing of the graph), ranking, and locking the evidence (live: a changed pack refused). Files: `templates/tour/`, `reports/tour.py`. Depends on: 9.1. Done when: the live steps really run, and each page shows when it was built.
- [x] **9.3 Steps 6 to 9 (1.5 h).** The case (claim 3120_12), the redrawn review form, the four outcomes (confirm, dismiss, request more information, a change of mind) with the auditor report for each, and what it showed. Files: `templates/tour/`, `reports/tour.py`. Depends on: 9.2. Done when: every replayed decision says "Demo replay, not saved", and nothing is written to a database.
- [x] **9.4 Open it and write it up (1 h).** Open the tour in the browser, except on GitHub's computer. Update the README and the GitHub check. Files: `reports/demo.py`, `README.md`, `.github/workflows/ci.yml`, `docs/learning/stage-9.md`. Depends on: 9.3. Done when: the pass check below passes.

**Tests:** every link leads to a page that exists; every page says the data is simulated; no page calls a claim fraudulent; replayed decisions are labelled and never saved; the tour builds with no databases running.

**Pass/fail check:** on a fresh copy, `uv run python -m fraudai.reports.demo` builds the tour and opens it, and `uv run pytest tests/unit` passes. Whether a recruiter gets through it in five minutes needs someone other than the owner; if nobody is available, it is recorded as open.

**Be able to explain:** why the review step is a replay; how the tour avoids making fake records look real; why the tour adds no fraud logic.

---

## Coverage

| ID | Tasks | ID | Tasks |
| --- | --- | --- | --- |
| F1 | 2.2, 3.2 | F8 | 6.1, 6.4 |
| F2 | 3.1, 3.2, 3.3 | F9 | 7.1, 7.3 |
| F3 | 4.1, 4.2, 4.3 | F10 | 5.2, 7.3 |
| F4 | 4.4, 8.2 | S1 | 2.4, 4.1 |
| F5 | 5.1 | S2 | 2.4, 4.2 |
| F6 | 6.1, 6.2 | S3 | 4.3 |
| F7 | 6.3, 6.4, 8.3 | S4 | 4.3 |

## Later

- Matching one person across messy names, phones and addresses
- Staged-accident rings
- A Databricks version of the data pipeline
