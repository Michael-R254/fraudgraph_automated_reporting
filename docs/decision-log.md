# Decision log

Where an entry differs from `SPEC.md`, the entry here applies until the spec is updated.

| # | Date | Decision | Reason |
| --- | --- | --- | --- |
| 1 | 2026-12-18 | Start again with the healthcare plan and an empty Git history | The earlier motor plan was dropped. Motor is now in the spec's "Later" list |
| 2 | 2026-12-18 | Report S2 and S3 on their own, as well as S1 to S4 together | S1 and S4 do not need a graph, so they must not be credited to it |
| 3 | 2026-12-18 | Rank with a simple trained model. Score each provider using a model that did not train on that provider | The spec did not say how the rank is made. Scoring a provider the model has already seen looks better than it is |
| 4 | 2026-12-18 | Store human decisions in their own table, pointing to the evidence pack | A locked pack cannot have a decision written into it later |
| 5 | 2026-12-18 | Use the 200-provider sample only to test that code runs | Random sampling removes most links between providers, which weakens S2 and S3 |
| 6 | 2026-12-18 | Fix the size-matched groups in stage 2, before any graph result is seen | This is the main test, so the groups must not be chosen to suit the answer |
| 7 | 2026-12-18 | The split script may read labels only to keep the same label balance, and prints nothing about them | A fair split needs the balance, but the held-out set must stay unexplored |
| 8 | 2026-12-18 | Call our billing baseline "close to" the preprint's, not "reproduced" | We use 80% of providers, so the score may differ |
| 9 | 2026-12-18 | S1: keep procedure codes on the claim. Two blank codes are not a match | The spec needs these codes but the graph model leaves them out |
| 10 | 2026-12-18 | S5: base case mix on inpatient share, diagnoses and chronic conditions | The spec does not define case mix |
| 11 | 2026-12-18 | Record the prompt version with each report | Auditors need it, and the pack is made before any prompt runs |
| 12 | 2026-12-18 | Add pandas, uv and Ruff | Reading the files, installing exact versions, and checking code style |
| 13 | 2026-12-18 | Approve the roadmap, including the stage 2 go/no-go rule | The rule is fixed before any result is seen, so it cannot be bent to fit |
| 14 | 2026-12-18 | S4: build it as a small check, but leave it out of the ranking model | No claim in this data falls after a recorded death, so S4 is the same for every provider |
| 15 | 2026-12-18 | S2: use patient state and county to test the "same area" explanation | The data has both, although the spec does not mention them |
| 16 | 2026-12-18 | Define "shares more than its size predicts": the most patients a provider shares with any one other provider is higher than in all 99 random shuffles. Each shuffle moves patients between providers within the same patient county, keeping every provider's number of patients and every patient's number of providers close to the real ones | The go/no-go rule did not say how to measure it. Fixed before seeing the result. Luck alone would flag about 1% of providers, against the rule's 5% |
| 17 | 2026-12-18 | Size groups: 1 to 21, 22 to 46, 47 to 113, and over 113 claims | Made by the rule in the roadmap and saved before any score was seen. The smallest two of the five starting groups had too few labelled providers, so they were joined |
| 18 | 2026-12-18 | Stage 2 test. Model A: total paid, number of claims, number of patients. Model B: the same, plus most patients shared with one provider, share of patients also seen elsewhere, number of providers sharing a physician, and share of physicians also seen elsewhere. Both use logistic regression on the same practice tests | Fixed before seeing any result. Model A includes all three size measures, so sharing cannot win just by being another way to measure size |
| 19 | 2026-12-18 | Do the shuffles in decision 16 by swapping pairs of patients, and undo any swap that gives a patient the same provider twice | A simple shuffle lost links in small counties and made normal neighbours look unusual. A test caught this before the real data was used. Counts are now exact, not just close |
| 20 | 2026-12-18 | Stage 2 outcome for the healthcare data: stop and rethink. Do not build the graph on it. Move to simulated motor claims from iFraudSimulator, with one dataset that has a planted network effect and one that does not | Sharing added nothing beyond billing volume (see `docs/model-document.md`). The second motor dataset checks that our method finds nothing when nothing is there. The spec and roadmap still describe the healthcare plan until a revision is approved |
| 21 | 2026-12-18 | Approve the motor spec and roadmap. They replace the healthcare versions, and decisions 2 to 18 apply only to the healthcare study unless repeated in `SPEC.md` | Connections added nothing in the healthcare data, so the method is now tested where the answer is known |
| 22 | 2026-12-18 | Stage 2 rule for motor: continue if connections add at least 0.03 PR-AUC and help in at least 8 of 10 repeats where the effect is planted, and add less than 0.01 where it is not | Fixed before any result. The numbers are a judgement, not taken from earlier results |
| 23 | 2026-12-18 | S1 may use connected claims confirmed as fraud, from training claims only | An insurer knows its past confirmed cases. Results are always shown with and without S1 |
| 24 | 2026-12-18 | Leave age and gender out of the ranking | Flagging people for either is hard to justify. It costs some accuracy, because the simulator links age to fraud |
| 25 | 2026-12-18 | Use a separate sealed pair (seed 49) instead of holding back 20% | Claims in one dataset are linked, so they cannot be cleanly separated |
| 26 | 2026-12-18 | Run R only inside Docker, to make the data | The simulator is written in R. Its GPL-3 code is run but not copied into this repository |
| 27 | 2026-12-18 | The loader refuses any file with a column it does not recognise, instead of looking for a list of answer columns | A list only catches the names we thought of. This also catches a renamed answer, unless it takes the name of a known column |
| 28 | 2026-12-18 | Motor baselines. Baseline 1: claim amount, largest first. Baseline 2: logistic regression on 14 inputs: `ClaimAmountOrig`, `ClaimAgeOrig`, `ClaimDate`, `Police`, `NrContractsPH`, `Coverage`, `BonusMalus`, `AgeCar`, `ValueCar`, `Fuel`, an earlier claim on the same policy within a year, claim amount divided by car value, `nPersons`, and whether there is a broker. Money amounts use logs | Fixed before any score was seen. An insurer would know all of these when the claim arrives. `nPersons` and having a broker are included so connections cannot win just by counting names on the form |
