# Report quality audit

24 December 2026, starting from commit `dbd33d1`. All data is simulated. A person decides about every claim.

## Executive summary

**The numbers were already safe. The words were not.** The project locked its evidence, worked out every number in code and blocked changed figures. But the wording checker looked only at numbers, names and a list of banned words. Of 14 made-up statements that cited a real evidence ID, 13 passed, including "The claim amount is 679.90, which the claimant inflated".

| Measure | Before | After | Pass mark | Met? |
| --- | --- | --- | --- | --- |
| Planted errors blocked, on 294 saved packs | 43.7% | 89.5% | 95% | **No** |
| Correct sentences wrongly blocked | 0 of 1,246 | 0 of 1,246 | 5% or less | Yes |
| Sentences marked "partly supported" in task 8.3 that are caught | 0 of 3 | 3 of 3 | None set | |
| Tests passing | 406 | 453 | All | Yes |

Three conclusions:

1. **The checker is much stronger, but still cannot judge meaning.** The evidence's own words can be put together wrongly. That is why the planted-error mark is not met.
2. **The LLM still adds nothing we can measure.** A summary filled in by code scored the same as the checked LLM summary, and was never blocked. See [Phase 6](#four-ways-of-writing-the-summary).
3. **No person has judged usefulness or readability.** Those criteria are marked "Not Evaluated", not "Pass".

## Existing architecture

| Step | What happens | Where |
| --- | --- | --- |
| Rank | A logistic regression scores new claims from 0 to 1. The top 10% go to a person. Age and gender are left out | `review()` in `src/fraudai/ranking/model.py` |
| Signals | Four fixed rules give "flagged", "nothing found" or "could not check" | `src/fraudai/signals/` |
| Lock | Facts, the main score reasons and signals get IDs and a fingerprint | `build()` and `lock()` in `src/fraudai/evidence/pack.py` |
| Word | A local LLM, `granite4.2:8b`, words up to five items that code chose | `plan()` and `summarise()` in `src/fraudai/reports/llm.py` |
| Check | Code checks each sentence against the evidence it cites | `check()` in `src/fraudai/reports/check.py` |
| Show | Templates fill in three reports | `report()` in `src/fraudai/reports/render.py` |
| Decide | A person's decision is stored permanently, apart from the pack | `src/fraudai/audit/decisions.py` |

**What the score means.** It only puts claims in order. Nobody has tested whether a score of 0.8 means an 80% chance (this is called calibration), so it must not be read as a probability.

**What the LLM sees.** Only the items `plan()` picks: flagged signals, what moved the score, and one innocent explanation. It never sees the score, the fraud answers or free text.

## Report generation pipeline, as it is now

```mermaid
flowchart LR
    P[("Locked pack")] --> S{"Data values safe<br/>to give the LLM?"}
    S -->|no| U["Code words the<br/>same items instead"]
    S -->|yes| L["LLM words the<br/>items code chose"]
    L --> C{"Every sentence<br/>supported?"}
    C -->|no, up to 3 tries| L
    C -->|still no| U
    U --> R
    C -->|yes| R["Page is filled in,<br/>then checked again"]
    P --> R
    P --> F["Code adds: how findings fit,<br/>what points the other way"]
    F --> R
    L -.-> A[("Verification log")]
```

## Weaknesses found

Each was reproduced before it was fixed.

| # | Severity | Weakness | Status |
| --- | --- | --- | --- |
| 1 | Critical | Invented statements passed if they cited a real ID (13 of 14 tried) | Fixed for new words |
| 2 | Critical | "This claim is confirmed in the simulated data. [S1]" passed. Only its neighbours are confirmed | Fixed |
| 3 | High | When S1 could not be checked, the Connections section still said "No connected claim is confirmed [S1]". This breaks a project rule. None of the 294 saved packs has this result, so no saved run was affected | Fixed |
| 4 | High | No record of what the checker blocked, or of any sentence's result | Fixed, as an ordinary file |
| 5 | High | The reports did not say how weak a flag was. Of 48 S1 flags, 37 rest on several confirmed claims that all share one party, and 23 would go if one fewer claim were confirmed | Fixed |
| 6 | High | The reports gave no limits on the score | Fixed |
| 7 | Medium | S1's innocent explanation, a busy garage, does not fit 28 of its 48 flags, where the claim has fewer connections than usual | Reduced: the report now says so. The pack's wording is unchanged |
| 8 | Medium | A flagged signal could be described without saying it was flagged (rows 50 and 89 of task 8.3) | Fixed |
| 9 | Medium | "4.2%" could become "4.2% of claims", a different fact (row 2 of task 8.3) | Fixed |
| 10 | Medium | A long data value would have been sent to the LLM, which could carry an instruction. The simulated data has none | Fixed |
| 11 | Low | A line break in a reply could end with the wrong message, "The LLM could not be used" | Fixed |
| 12 | Low | Seven pieces of S2 advice did not match what set off the flag | Fixed |
| 13 | Medium | False sentences made from the evidence's own words can pass | **Open** |

## What was added

- **A closed vocabulary.** A sentence may use only words from the evidence it cites, plus a short list of joining words (`_new_words()` in `check.py`). This suits a task where the LLM only rewords facts.
- **Two meaning rules.** An innocent explanation must be called possible, and only counted or listed claims may be called confirmed (`_meaning()`).
- **Five verdicts.** Each sentence is supported, partially supported, unsupported, contradicted or unverifiable (`verify()`). One critical error stops the whole summary.
- **A second gate.** `report()` checks the summary again, then every marked figure and evidence ID on the page (`check_page()`).
- **An audit trail.** Every attempt, passed or blocked, is added to `output/verification/log.jsonl`. The auditor report shows the counts.
- **Analysis written by code.** "How the findings fit together" and "What points the other way" are in the investigator and auditor reports (`src/fraudai/reports/findings.py`). All three reports say how far to trust the score.
- **An evaluation command** with pass marks in `config/report_quality.yaml`, set before its first run.

No package was added. The packs, the ranking, the prompt and the model did not change.

## Measures

| Measure | Counted as | Out of | Main limit |
| --- | --- | --- | --- |
| Claim support rate | Sentences with verdict "supported" | All sentences | "Supported" means no rule was broken, not that a person agreed |
| Unsupported rate | Verdict "unsupported" | All sentences | Includes true sentences that do not use the fact's exact name |
| Contradiction rate | Verdict "contradicted" | All sentences | Needs an evidence ID to compare with |
| Numerical accuracy | Numbers found in the cited evidence | All numbers | A right number can describe the wrong thing |
| Numbers anywhere in the pack | Numbers found in any evidence | All numbers | Counts a rounded number as missing. Used to be fair to text without IDs |
| Traceability rate | Sentences ending in a known ID | All sentences | Shows a link, not that it supports the sentence |
| Required coverage | Planned items with a supported sentence | Items code planned | Covers what code chose, not all a reader might want |
| Uncertainty wording | "Confirmed" used with "in the simulated data" or as a label | Sentences saying "confirmed" | One kind of uncertainty only |
| Critical errors | Contradictions, new words, banned words, wrong "confirmed" | A count | Does not see errors in sentences without an ID |
| Consistency | Claims whose two summaries state the same facts | Claims with both summaries written | Same settings and seed, so it tests repeatability, not robustness |

These are counted by code. **Readability, insight and usefulness are not measured.** They need people.

## Results

### Planted errors

Code put known errors into sentences from all 294 saved packs of runs 104 and 105, so the right answer is known. Command: `uv run python -m fraudai.reports.evaluate planted 104 105`.

| Kind of error | Tried | Blocked before | Blocked after |
| --- | --- | --- | --- |
| Number changed | 1,176 | 1,176 | 1,176 |
| Wrong evidence ID | 1,176 | 1,176 | 1,176 |
| Evidence ID removed | 1,246 | 1,246 | 1,246 |
| Direction reversed | 1,094 | 1,094 | 1,094 |
| Result changed, negated or qualifier dropped | 178 | 178 | 178 |
| Percentage of the wrong thing | 104 | 0 | 104 |
| Invented statement | 3,528 | 0 | 3,528 |
| Innocent explanation stated as fact | 1,176 | 0 | 1,176 |
| This claim called confirmed | 294 | 0 | 294 |
| Evidence words recombined, with no rule aimed at them | 1,176 | 0 | **0** |
| **All** | **11,148** | **43.7%** | **89.5%** |

**Read the total with care.** It depends on how many of each kind were planted, and the same assistant wrote the rules and most of the errors. The rows matter more than the total. The last row was added on purpose, to show what is still missed: "The cut-off is the car's value. [S4]" passes.

### Four ways of writing the summary

20 claims, 10 with a flagged signal and 10 without, chosen in a fixed random order from runs 104 and 105. Command: `uv run python -m fraudai.reports.evaluate compare 20 104 105`. Model `granite4.2:8b`, prompt `76ee53fa`.

| Measure | 1. Code template | 2. Standard LLM | 3. Grounded LLM | 4. Grounded and verified |
| --- | --- | --- | --- | --- |
| Summaries written | 20 of 20 | 20 of 20 | 20 of 20 | 19 of 20 |
| Sentences | 90 | 104 | 90 | 85 |
| Claim support rate | 100% | 0%, no IDs | 87.8% | 100% |
| Contradiction rate | 0% | Cannot be measured | 1.1% | 0% |
| Numerical accuracy, against cited evidence | 100% | 0%, no IDs | 100% | 100% |
| Numbers anywhere in the pack | 100% | 48.7% | 100% | 100% |
| Required coverage | 100% | 0%, no IDs | 87.8% | 100% |
| Critical errors | 0 | Cannot be measured | 3 | 0 |
| Sentences naming fraud or suspicion | 0 | 27 | 0 | 0 |
| Consistency over two runs | Always the same | Not tested | Not tested | 19 of 19 |

"Grounded" is the first reply before any check. Way 4 passes all ten marks that apply to it, but **its 100% is partly built in**, because the same checker decides what is shown. It proves the gate works, not that every sentence is good.

**The standard LLM.** Its zeros mostly mean "no evidence IDs", and its 48.7% is mostly rounding, so the assistant also read all 20 summaries. This was not a hand check by a person. It found:

- All 20 gave a currency, usually pounds and once dollars. The data has none.
- One read the claim ID `2734_11` as "a value of approximately £2,734". The claim is for 85.35.
- 6 of the 10 claims with a flagged signal never said so. For `3348_11`, where S1 is flagged, it said "no fraud indicators were found in the signals".
- 4 called the ranking score a "fraud score" or similar.

**The grounded LLM.** 11 of 90 sentences were blocked. Most were true but reworded, such as "The policyholder has 1 contract", so the checker is strict. The new rules caught three the old checker passed, including one where the model repeated its instructions: "use the item's name word for word".

**Is the extra complexity worth it?** Grounding and checking clearly beat a plain request. But the template matched way 4 on every measure, never failed and needs no model. 42 of the 85 checked LLM sentences are identical to the template's.

### Tests

All 453 tests passed on 24 December 2026: 407 unit tests and 46 integration tests against the real databases. Tests check facts, verdicts and rules, not exact LLM wording.

| Scenario | Test |
| --- | --- |
| High-risk, low-risk and conflicting evidence | `test_the_sample_claims_say_what_their_evidence_shows`, `test_weak_and_strong_links_are_told_apart` |
| Missing data | `test_connections_never_say_none_when_they_could_not_be_checked`, `test_could_not_check_is_never_listed_as_nothing_found` |
| Malformed input | `test_a_broken_short_or_longer_reply_is_not_used`, `test_a_line_break_in_a_reply_does_not_hide_a_sentence_or_look_like_no_llm` |
| Possible false positive | `test_the_busy_garage_explanation_is_checked_against_the_counts` |
| Prompt injection | `test_an_instruction_hidden_in_a_data_value_never_reaches_the_llm` |
| Repeated generation | `test_consistency_compares_facts_and_not_wording`, and the comparison above |
| Fabricated statements | `test_every_planted_error_is_blocked_for_the_right_reason`, `test_planted_errors_are_blocked_except_the_known_gap` |
| Known gap | `test_a_false_meaning_can_still_pass` |

**Not covered:** extreme numbers have no test of their own. "Contradictory model outputs" is tested only as signals and reasons that disagree, because there is one model.

## Compliance matrix

"Previous" is commit `dbd33d1`. Test files are in `tests/unit/` unless stated.

| Criterion | Previous status | Current status | Implementation evidence | Test evidence |
| --- | --- | --- | --- | --- |
| 1. Factual accuracy | Fail | Partial | `_new_words()`, `_meaning()` in `check.py` | `test_report_check.py`. Recombined words still pass |
| 2. Numerical fidelity | Pass | Pass | `_facts()`, `check_page()` in `check.py` | `test_render.py`, `tests/integration/test_reports.py` on all 294 packs |
| 3. Information coverage | Partial | Pass | `findings.py`, `limits` in `templates/parts.html`, `omissions()` | `test_findings.py`, `test_every_flagging_report_says_how_far_to_trust_the_score` |
| 4. Analytical depth | Partial | Partial | `together()`, `pointing_away()` in `findings.py` | `test_findings.py` checks they are right. Nobody has judged their value |
| 5. Evidence traceability | Partial | Pass | `verify()`, `check_page()`. Fixed wording about test results names its source instead of an ID | `test_a_page_with_a_wrong_figure_or_unknown_id_is_found` |
| 6. Uncertainty and responsible interpretation | Partial | Partial | `limits`, the "confirmed" and "possible" rules | `test_report_check.py`. The score has not been calibrated |
| 7. Readability and practical utility | Not Evaluated | Not Evaluated | S2 advice corrected in `suggested_checks()` | Advice is tested. The reader test was not run (decision 53) |
| 8. Reproducibility | Partial | Pass | Fixed settings in `ask()`, `consistency()` in `evaluate.py` | 19 of 19 claims gave the same facts twice, on one computer |
| 9a. Privacy | Partial | Partial | Codes instead of names. The LLM runs locally | `test_the_model_is_only_reached_on_this_computer`. Reading reports needs no login |
| 9b. Fairness | Partial | Partial | Age and gender left out | `test_the_auditor_report_is_right_that_age_and_gender_are_not_used`. Stand-ins are not tested |
| 9c. Security, including prompt injection | Partial | Pass | `safe_values()` in `llm.py`, escaping in `render.py` | Injection and escaping tests |
| Claim-level verification | Partial | Pass | `verify()`, second gate in `report()` | `test_a_summary_that_would_fail_its_checks_is_never_shown` |
| Verification audit trail | Fail | Partial | `log_verification()` in `llm.py` | `test_every_attempt_is_logged_with_its_verdicts`. The file can be edited |
| Automated evaluation | Partial | Pass | `evaluate.py`, `config/report_quality.yaml` | `test_evaluate.py` |

## Remaining limitations

- **Meaning.** False sentences made from the evidence's own words can pass.
- **Strictness.** True rewordings are blocked. One of 20 claims got no LLM summary. Since decision 60, code's wording is shown instead.
- **One model, one computer, 20 claims.** Another model could behave differently.
- **No human check.** RQ2's hand check of 100 sentences and RQ3's reader test are still open.
- **The log is an ordinary file.** Unlike decisions, it can be edited or deleted.
- **Possible unfair stand-ins.** Number of contracts carries the most weight in the model and may stand in for being a newer or younger customer.
- **Older examples.** `docs/examples/`, the pictures and the demo video show the layout before this audit.
- **Task 8.3's 97.0% is unchanged.** It was measured with the old checker. The new one would block 4 of those 101 sentences: one of the three marked "partly" and three that were true but badly worded. It would also send back the other two "partly" sentences for leaving out a flag.

## Recommended next steps

1. **Decide whether to keep the LLM.** Since decision 60, the code template steps in when the LLM fails. It could also replace the LLM completely.
2. **Do the hand check** in `output/sentence_check/sheet.csv`. It is the best test of the gap that remains.
3. **Run the reader test**, to learn whether the new sections help.
4. **Test the score's calibration** before anyone reads it as a probability.
5. **Move the log to Postgres** if summaries ever become part of the official record.

## Research used

| Source | What was read | What it supports here |
| --- | --- | --- |
| [Mayfield et al. (2024)](https://arxiv.org/abs/2405.00982) | Full text, apart from one figure | Judging each sentence by whether its citation supports it, measuring coverage of required facts, and treating missing information as something to report |
| [Thomson and Reiter (2020)](https://aclanthology.org/2020.inlg-1.22/) | Key sections | Error categories: number, name, word, context, not checkable. They found an automatic metric caught only 34% to 39% of errors, so our own checker should not be trusted alone |
| [Yang et al. (2024), DataTales](https://aclanthology.org/2024.emnlp-main.601/) | Key sections | Models did unacceptably poorly at predicting key numbers (under 30%). Insight was scored by people |
| [Yang et al. (2025), KAHAN](https://aclanthology.org/2025.findings-emnlp.1405/) | Key sections | Building analysis up from single findings to pairs and groups. It does this with an LLM; we use fixed rules |

**Not read:** Thomson et al. (2023), *Evaluating factual accuracy in complex data-to-text*, was behind a publisher page. The 2020 paper by two of its authors was used instead.

**Our own engineering choices, not from these papers:** the closed vocabulary, the five verdicts' exact rules, the pass marks, dropping a whole summary for one error, and the "one fewer confirmed claim" test.
