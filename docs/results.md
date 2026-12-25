# Results

Every result is from simulated data. A person decides what happens to a claim. The fraud was planted by a simulator, so these results show whether the method finds a known pattern. They do not show that it catches real fraud.

## Every outcome at a glance

The outcomes and targets are from `SPEC.md`. Both datasets are always shown together: in the network dataset, fraud was made more likely near other fraud; in the no-network dataset, it was not.

| Outcome | Target | Result | Met? |
| --- | --- | --- | --- |
| Connections help when the effect is planted | Meets the stage 2 rule, and again on the final pair | Network PR-AUC gain +0.154 on development, +0.069 on the final pair, both better in 10 of 10 repeats | **Yes**, with half the gain on the final pair |
| Connections do not help when it is not | Meets the stage 2 rule, and again on the final pair | No-network gain -0.001 on development, -0.0006 on the final pair | **Yes** |
| Figures are trustworthy | No wrong numbers or unknown evidence IDs | Every figure in every report matches its pack, for all 294 saved packs. The checker blocks every planted error. No wrong number was found in 101 checked sentences | **Yes**, by automatic tests. The checker cannot judge meaning |
| Wording is trustworthy | At least 95% of checked sentences fully supported | 98 of 101 (97.0%) | **Yes on an assistant check.** The hand check is still open |
| Results are repeatable | Same inputs, same ranking and evidence pack | The comparison writes identical files twice. Runs 104 and 105 were rebuilt exactly from the log | **Yes**, from the commits each run allows |
| Easy to inspect | A new user can run a small demo from the README | GitHub runs the demo on a clean computer after every push, with no databases or passwords. Since stage 9 it also builds a guided tour | **Yes on a clean computer.** No new person has tried it yet, and whether a recruiter gets through the tour in five minutes is open |
| RQ3: tailored reports and a generic one | No target. Usability insight only | Designed, with rules fixed in advance, but not run (decision 53) | **Not run** |

## RQ1: do connections find fraud that claim details miss? (tasks 4.4 and 8.2)

**Result: yes where the effect was planted, and no where it was not, on both the development pair and the sealed final pair. But on the final pair the gain was less than half as large, and almost all of it came from links to confirmed cases (S1).**

"Gain" is the rise in PR-AUC from ranking 2 (claim details) to ranking 4 (adding connections and confirmed cases), averaged over 10 repeats. PR-AUC measures how well fraud is placed near the top of the list. The rule was approved on 18 December 2026, before any result was seen. The final pair (seed 49) was opened once, with its rules committed first (decision 48).

| Part of the rule | Needed | Development pair | Final pair |
| --- | --- | --- | --- |
| Network: average gain | At least 0.03 | +0.154 | **+0.069** |
| Network: repeats with a gain | At least 8 of 10 | 10 of 10 | **10 of 10** |
| No network: average gain | Below 0.01 | -0.001 | **-0.0006** |
| Network: gain from connections alone (S2), for comparison | No rule | +0.024 | +0.004 |

Share of the fraud found by checking the top 10% of claims. By chance it would be 10%.

| Ranking | Network: development | Network: final | No network: development | No network: final |
| --- | --- | --- | --- | --- |
| 1. Claim amount | 10.9% | 10.2% | 11.4% | 10.1% |
| 2. Claim details | 36.0% | 37.7% | 23.7% | 23.8% |
| 3. Adding connections (S2) | 39.2% | 37.7% | 22.6% | 25.1% |
| 4. Adding connections and confirmed cases (S1 and S2) | **51.8%** | **49.1%** | **22.3%** | **25.1%** |

**What is weaker than it looks.**

- **The final pair is the fairer estimate.** The development pair had been studied for days, so part of its larger gain was probably luck.
- **Connections alone barely help here.** What helps is knowing that neighbouring claims were already confirmed in the simulated data. Here 80% of claims have a known answer. A real insurer would know far fewer, so its gain would probably be smaller.
- **One fresh pair is one test.** A second final pair could land elsewhere.

The full tables, with spreads and checks for mistakes, are in [model-document.md](model-document.md).

## RQ2: do generated sentences stay true to the evidence? (task 8.3)

**Result: 98 of 101 sentences (97.0%) were fully supported by their evidence, above the 95% target. No sentence was wrong. But this was checked by the assistant, not by hand, so the spec's hand check is still not done. And none of the sentences added anything to the evidence it was given.**

The rules were agreed and committed before any sentence was made (decision 49, commit `9faf36c`). Code took claims below the top 20 of runs 104 and 105, in a fixed random order, and the local model `granite4.2:8b` (prompt `76ee53fa`) wrote summaries until there were 24 summaries and 101 sentences. The checker blocked none of them. Each sentence was compared with the exact evidence it cites. The sheets and summaries are in `output/sentence_check/`, which Git does not track.

**Who checked.** The owner chose to have the assistant mark the sentences (decision 50). The assistant fixed its rules before marking any row. An AI checking an AI's wording is weaker than the hand check SPEC.md asks for, so RQ2's hand check remains open.

| | Network | No network | Both |
| --- | --- | --- | --- |
| Sentences | 51 | 50 | 101 |
| Supported | 49 | 49 | **98 (97.0%)** |
| Partly | 2 | 1 | 3 |
| Not supported | 0 | 0 | 0 |
| Adds something beyond the evidence | 0 | 0 | **0** |

**The three marked partly.**

| Row | Evidence | What went wrong |
| --- | --- | --- |
| 2 | R2 | "4.2% of typical checked claims do" describes a different quantity. The evidence says a typical claim's share of confirmed neighbours is 4.2% |
| 50 | S4 | The numbers are right, but it leaves out that signal S4 was flagged |
| 89 | S4 | The same as row 50 |

**What else was found.**

- **59 of 101 sentences copy the evidence word for word**, apart from a full stop. The other 42 change the wording only. None adds any information, which confirms the stage 6 finding.
- **13 sentences have garbled grammar**, such as "The policyholder contracts the policyholder has is 1". They were marked supported because the fact is still clear. A stricter reader might mark some of them partly. With 3 more marked partly, the result would fall below 95%. So the pass is close, and depends on judgement.
- **The checker passed all three partly sentences.** It confirms numbers and evidence IDs, not meaning. This is the known gap from stage 6, now seen in practice.
- **Only 11 of the 101 sentences describe a flagged signal.** Most claims below the top 20 have none, so the check mostly covers sentences about what moved the score.

**What it means.** The wording stayed accurate, but it added nothing a template could not. The evidence tables in each report carry the information, and the summary repeats it.

**Since then (24 December 2026).** An audit found that the checker passed made-up statements that cited a real ID. It was tightened, and now catches all three "partly" sentences above. The 97.0% was measured before that and is unchanged. See [report-quality-audit.md](report-quality-audit.md).

## Figures are trustworthy (tasks 6.1 to 6.3)

**Result: met by automatic tests. No wrong number or unknown evidence ID has been found in a report.**

- **Reports.** Every report is filled from one locked pack by code. A test reads every marked figure in the investigator, handler, auditor and reader-test generic reports, for all 294 saved packs, and checks that each one is the figure in the pack (`check_shared_figures` in `tests/unit/test_render.py`, run over the saved packs by `tests/integration/test_reports.py`). A test on a small hand-made pack checks that every evidence ID a report shows exists in that pack.
- **LLM wording.** The checker blocks every planted error in its tests: uncited sentences, unknown IDs, changed, rounded or swapped numbers, swapped signal results, and banned words such as "fraudulent" (`tests/unit/test_report_check.py`). In use, it passed 40 of 40 stage 6 summaries within three attempts, all 24 summaries in task 8.3, and all 4 in the reader test.
- **The gap.** The checker confirms numbers and IDs, not meaning. In task 8.3 it passed a sentence that gave a correct number for the wrong quantity (row 2). That is not a wrong number, but a reader could be misled. The evidence tables are always shown below the summary for this reason.

## Results are repeatable (tasks 4.4 and 5.2)

**Result: met. The same inputs gave the same ranking and the same evidence packs.**

- `uv run python -m fraudai.ranking.compare` wrote identical files on two runs.
- The review list is the same whatever order the rows are read in (`tests/unit/test_model.py`). Working out both review lists twice from the graph gives the same packs (`tests/integration/test_packs.py`), and locking the same facts again creates no new version (`tests/unit/test_pack.py`).
- Runs 104 and 105, with their 294 packs, were saved in Postgres and rebuilt exactly from the run log. `tests/integration/test_reproduce.py` rebuilds a stored pack on every test run.
- **The limit.** A run can only be rebuilt by the code it was made with. Runs 104 and 105 now rebuild only from commits `9bdbe02` to `dd33552`, because task 8.2 added ranking code. The auditor report gives the command and the commit.

## Easy to inspect (task 8.1)

**Result: met on a clean computer, but not yet tried by a new person.**

`uv run python -m fraudai.reports.demo` needs no Docker, passwords or LLM. GitHub runs it after every push, on a new computer, before `.env` or any database exists (`.github/workflows/ci.yml`). It shows both datasets' results, checks four saved packs, refuses a copy with one number changed, and writes four investigator reports. The demo makes investigator reports only, and has no "could not check" example, because none of the 294 saved packs has one.

Stage 9 added a guided tour to the same command (decision 54). It builds nine pages in `output/tour/` and opens them in the browser. Two steps run live when it is built, and the review is a labelled replay that saves nothing. Nobody other than the owner has tried it, so whether a recruiter gets through it in about five minutes is still open.

## RQ3: do tailored reports support better decisions than a generic one? (task 8.4)

**Not run. RQ3 has no answer.** No readers were available, and the owner chose not to run the self-check either (decisions 52 and 53). The test below was designed, and its rules agreed and committed before any case was chosen (decision 51, commit `96cd10f`). The pages and blank answer sheets were made from commit `88ce1af` and are kept, so it can be run later without changes.

- **What is compared.** The investigator report against a generic version made by code from the same locked pack. The generic version shows every fact as plain tables, with no suggested checks, no next action and no order chosen for a reader. Both carry the same LLM summary, made once and frozen.
- **Cases.** A: `46_network/3120_12`, chosen by hand because its innocent explanation does not fit. Chosen by code with the fixed seed: B, `46_network/8882_11`, no signal flagged; C, `46_no_network/3333_12`, a signal flagged; D, `46_no_network/1381_11`, no signal flagged. All four summaries passed the checker.
- **Readers.** 5 to 8 people the owner knows, coded R1 to R8, with no names recorded. Each sees every case once, two in each version, and every case is seen both ways.
- **Limits known before the test.** Readers play a role and are not investigators. Four cases is few. No saved pack has a "could not check" result to test. The page titles name the version, "investigator report" or "generic report", which may sway a reader's preference.
