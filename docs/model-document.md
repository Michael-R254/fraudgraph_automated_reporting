# Model document

- **Purpose:** rank simulated motor claims for human review. It does not decide that fraud occurred.
- **Not for:** rejecting claims, live use, or judging real people.
- **Data:** see [data-notes.md](data-notes.md).
- **Method and motor results:** below, including poor results.
- **Known limits:** the fraud is planted by a simulator, so results show whether the method works, not whether it catches real fraud.

## Motor baselines (task 2.3)

From `uv run python -m fraudai.ranking.baseline`, on the development pair. All data is simulated. The inputs and model were fixed first: see decision 28.

| Dataset | Ranking | PR-AUC | By chance | ROC-AUC | Fraud found in the top 10% |
| --- | --- | --- | --- | --- | --- |
| Network (359 fraud) | Claim amount alone | 0.048 (spread 0.006) | 0.049 | 0.475 (spread 0.033) | 10.9% (spread 2.8) |
| Network | Claim details | 0.172 (spread 0.024) | 0.049 | 0.804 (spread 0.022) | 36.0% (spread 4.3) |
| No network (367 fraud) | Claim amount alone | 0.052 (spread 0.006) | 0.050 | 0.505 (spread 0.032) | 11.4% (spread 3.4) |
| No network | Claim details | 0.104 (spread 0.013) | 0.050 | 0.735 (spread 0.020) | 23.7% (spread 4.2) |

- Scores are averaged over 10 repeats. Spread is the standard deviation over 50 practice tests.
- Claim amount alone is no better than chance.
- Claim details do better on the network dataset. A likely reason is that the number of people and having a broker reveal part of the planted effect. This has not been tested.
- The simulator uses claim amount, `ClaimAgeOrig` and number of contracts to decide fraud, so this baseline may look better than it would on real claims.
- Check for leaks: with the answers scrambled, claim details scored about the same as chance (PR-AUC 0.047 and 0.054).

## Stage 2 test: do connections add anything beyond claim details? (task 2.4)

**Result: yes where the effect was planted, and no where it was not. The approved rule says "continue".** The owner decided to continue: see decision 30.

From `uv run python -m fraudai.ranking.quick_links`, on the development pair. All data is simulated. The measures were fixed first: see decision 29.

| Dataset | Inputs | PR-AUC | ROC-AUC | Fraud found in the top 10% |
| --- | --- | --- | --- | --- |
| Network | Claim details | 0.172 (spread 0.024) | 0.804 (spread 0.022) | 36.0% (spread 4.3) |
| Network | Adding connected claims | 0.203 (spread 0.033) | 0.821 (spread 0.021) | 40.3% (spread 5.3) |
| Network | Adding confirmed share too | 0.331 (spread 0.047) | 0.870 (spread 0.017) | 52.7% (spread 5.0) |
| No network | Claim details | 0.104 (spread 0.013) | 0.735 (spread 0.020) | 23.7% (spread 4.2) |
| No network | Adding connected claims | 0.105 (spread 0.015) | 0.734 (spread 0.021) | 22.7% (spread 4.1) |
| No network | Adding confirmed share too | 0.104 (spread 0.015) | 0.731 (spread 0.021) | 22.5% (spread 3.9) |

| Part of the rule | Needed | Result |
| --- | --- | --- |
| Network: average PR-AUC gain, all three measures | At least 0.03 | **+0.159** |
| Network: repeats with a gain | At least 8 of 10 | **10 of 10** |
| No network: average gain, all three measures | Below 0.01 | **-0.001** |

Without confirmed cases, the gain was +0.031 on the network dataset and +0.001 on the other.

**Checks for mistakes.** A separate method gave the same connection counts and the same confirmed share. With scrambled answers, the gain was between -0.0004 and +0.0011. Two runs gave identical output.

**What this does and does not show**

- The measures closely match how the simulator plants its effect. This shows the method recovers a known pattern, not that it catches real fraud.
- Most of the gain needs confirmed fraud cases. Here 80% of claims have a known answer. A real insurer would know far fewer, so its gain would probably be smaller.
- The 10 repeats reuse the same claims, so 10 of 10 is not 10 separate pieces of evidence. The sealed final pair is the independent test.
- There are no calendar dates, so connected claims may include later ones that an insurer would not yet have.

## Stage 4: four rankings compared (task 4.4)

**Result: connections helped where the effect was planted, and did not where it was not.** Most of the gain came from confirmed cases (S1).

From `uv run python -m fraudai.ranking.compare`, on the development pair. All data is simulated. The inputs were fixed first: see decision 37.

| Dataset | Ranking | PR-AUC | ROC-AUC | Fraud found in the top 10% |
| --- | --- | --- | --- | --- |
| Network | 1. Claim amount | 0.048 (spread 0.006) | 0.475 (spread 0.033) | 10.9% (spread 2.8) |
| Network | 2. Claim details, with the S3 and S4 facts | 0.172 (spread 0.024) | 0.804 (spread 0.022) | 36.0% (spread 4.3) |
| Network | 3. Adding S2 | 0.195 (spread 0.031) | 0.820 (spread 0.021) | 39.2% (spread 5.1) |
| Network | 4. Adding S2 and S1 | 0.326 (spread 0.046) | 0.869 (spread 0.017) | 51.8% (spread 5.1) |
| No network | 1. Claim amount | 0.052 (spread 0.006) | 0.505 (spread 0.032) | 11.4% (spread 3.4) |
| No network | 2. Claim details, with the S3 and S4 facts | 0.104 (spread 0.013) | 0.735 (spread 0.020) | 23.7% (spread 4.2) |
| No network | 3. Adding S2 | 0.104 (spread 0.015) | 0.734 (spread 0.021) | 22.6% (spread 4.0) |
| No network | 4. Adding S2 and S1 | 0.103 (spread 0.015) | 0.731 (spread 0.021) | 22.3% (spread 4.0) |

| PR-AUC gain over ranking 2 | Network | No network |
| --- | --- | --- |
| Ranking 3 | +0.024, better in 10 of 10 repeats | -0.0002, better in 4 of 10 |
| Ranking 4 | **+0.154, better in 10 of 10** | **-0.001, better in 2 of 10** |

Ranking 4 meets the stage 2 rule. This is not a fresh test, because stage 2 results on the same data had already been seen.

**The new S2 inputs did not beat the simpler stage 2 counts.** Splitting connections into above and below usual gave 0.195, against 0.203 for plain counts. With S1 added, it was 0.326 against 0.331. We kept the agreed inputs instead of switching after seeing the result.

**The review list.** One practice group plays the part of newly arrived claims, and the top 10% go to a person.

| | Network | No network |
| --- | --- | --- |
| New claims, and how many go to a person | 1,465, then 147 | 1,464, then 147 |
| Fraud cases on the list | 40 of 72 | 18 of 74 |
| Claims on the list with no signal flagged | 92 | 132 |

Many listed claims have no signal flagged, because the ranking also uses claim details. In the model for this practice group, the number of contracts a policyholder has carries the most weight, and more contracts means a lower score. Reports must give these reasons too.

**Checks for mistakes.** With scrambled answers, every ranking scored between 0.047 and 0.052, about the same as chance. Two runs gave identical files.

## Stage 8: the sealed final pair (task 8.2)

**Result: the stage 2 rule was met again. Connections helped where the effect was planted, and did not where it was not. But the gain was less than half the development gain, and almost all of it came from confirmed cases (S1).**

The rules were written down and committed before the answers were opened (decision 48, commit `670cb0e`). The answers were opened once, on 22 December 2026 from commit `599fcf4`, by `uv run python -m fraudai.ranking.final_test run`. Nothing was changed or run again afterwards. The full record is in `data/processed/final_test.csv`, which Git does not track. All data is simulated.

| Dataset | Ranking | PR-AUC | ROC-AUC | Fraud found in the top 10% |
| --- | --- | --- | --- | --- |
| Network (374 fraud) | 1. Claim amount | 0.051 (spread 0.006) | 0.492 (spread 0.025) | 10.2% (spread 2.8) |
| Network | 2. Claim details, with the S3 and S4 facts | 0.186 (spread 0.029) | 0.797 (spread 0.019) | 37.7% (spread 4.3) |
| Network | 3. Adding S2 | 0.189 (spread 0.027) | 0.806 (spread 0.019) | 37.7% (spread 4.9) |
| Network | 4. Adding S2 and S1 | 0.255 (spread 0.038) | 0.846 (spread 0.017) | 49.1% (spread 4.0) |
| No network (375 fraud) | 1. Claim amount | 0.050 (spread 0.007) | 0.477 (spread 0.035) | 10.1% (spread 3.3) |
| No network | 2. Claim details, with the S3 and S4 facts | 0.106 (spread 0.017) | 0.728 (spread 0.023) | 23.8% (spread 4.3) |
| No network | 3. Adding S2 | 0.107 (spread 0.015) | 0.731 (spread 0.023) | 25.1% (spread 4.4) |
| No network | 4. Adding S2 and S1 | 0.105 (spread 0.015) | 0.730 (spread 0.024) | 25.1% (spread 4.6) |

| Part of the rule | Needed | Final pair | Development pair, for comparison |
| --- | --- | --- | --- |
| Network: ranking 4's average PR-AUC gain over ranking 2 | At least 0.03 | **+0.069** | +0.154 |
| Network: repeats with a gain | At least 8 of 10 | **10 of 10** | 10 of 10 |
| No network: average gain | Below 0.01 | **-0.0006** | -0.001 |

**What this shows.** The method found the planted pattern in data it had never seen, and stayed quiet where there was none. Every network repeat gained between 0.058 and 0.090.

**What is weaker than before.**

- **The gain halved.** Ranking 4 gained 0.069, against 0.154 on the development pair. Part of the development result was probably luck in that one pair. The final pair is the fairer estimate.
- **S2 alone added almost nothing.** Connections without confirmed cases gained 0.004 (better in 9 of 10 repeats), against 0.024 before. So in this data, knowing that a claim has many links helps very little. What helps is knowing that its neighbours were already confirmed in the simulated data, which is S1.
- **One fresh pair is one test.** A second final pair could land elsewhere.

**What it cannot show.** The effect was planted by the simulator, so this shows that the method can find a known pattern. It does not show that graphs catch real fraud.

# Healthcare study (finished)

This was the first version of the project, on public healthcare claims. Its code is under the Git tag `healthcare-study`, and the commands below work only there. Labels applied to providers, not claims, and nobody has documented how they were assigned.

## Baseline: ranking by total reimbursement (task 2.4)

From `uv run python -m fraudai.ranking.baseline`. It uses the 4,328 development providers, of which 405 (9.4%) are labelled. Nothing is trained.

| Providers | Labelled | PR-AUC | By chance | ROC-AUC | Labelled providers found in the top 10% |
| --- | --- | --- | --- | --- | --- |
| All 4,328 | 405 | 0.671 (spread 0.047) | 0.094 | 0.934 (spread 0.013) | 62.7% |
| 1 to 21 claims: 1,780 | 38 | 0.213 (spread 0.107) | 0.021 | 0.896 (spread 0.064) | 73.7% |
| 22 to 46 claims: 825 | 47 | 0.468 (spread 0.143) | 0.057 | 0.919 (spread 0.035) | 66.0% |
| 47 to 113 claims: 863 | 84 | 0.541 (spread 0.126) | 0.097 | 0.906 (spread 0.035) | 52.4% |
| Over 113 claims: 860 | 236 | 0.793 (spread 0.047) | 0.274 | 0.893 (spread 0.029) | 32.6% |

- The preprint reports 0.938 ROC-AUC and 0.688 PR-AUC on all providers. Ours is close to that.
- Spread is the standard deviation over 50 practice tests. It is wide in the small groups, which have few labelled providers.
- PR-AUC should not be compared between rows, because the share of labelled providers differs.
- In the largest group, the top 10% has room for only 86 of 236 labelled providers, so 36% is the best possible.
- Ranking by number of claims is much weaker: 0.376 PR-AUC and 0.802 ROC-AUC. What matters is the money paid, not just how many claims there are.

## Stage 2 test: does sharing add anything beyond billing volume? (task 2.5)

**Result: no. The approved rule says "stop and rethink".**

From `uv run python -m fraudai.ranking.quick_sharing`. It takes about a minute, and two runs gave identical output.

| Part of the rule | Needed | Result |
| --- | --- | --- |
| Providers sharing more patients than their size predicts | At least 5% | **3.3%** (179 of 5,410) |
| Repeats where sharing improved PR-AUC, averaged over size groups | At least 8 of 10 | **1 of 10** (average gain -0.0021) |
| Billing alone, ROC-AUC | At least 0.60 | 0.934 |

| Providers | PR-AUC, volume only | With sharing | Gain | Better in |
| --- | --- | --- | --- | --- |
| All sizes | 0.683 | 0.681 | -0.002 | 0 of 10 |
| 1 to 21 claims | 0.218 | 0.214 | -0.005 | 3 of 10 |
| 22 to 46 claims | 0.472 | 0.475 | +0.004 | 7 of 10 |
| 47 to 113 claims | 0.547 | 0.541 | -0.005 | 1 of 10 |
| Over 113 claims | 0.806 | 0.804 | -0.002 | 0 of 10 |

### Checks for mistakes

These were one-off checks made after the result. None of them changed the test.

| Question | Answer |
| --- | --- |
| Was sharing counted correctly? | Yes. A separate method gave the same count for every provider |
| Was 3.3% down to one set of random shuffles? | No. Three new seeds together also gave 3.3% |
| Does the shuffle test raise false alarms? | Rarely. On scrambled data it flagged 0.5% |
| Could the model comparison see a useful measure? | Yes. A planted useful measure gained in 10 of 10 repeats, and a useless one in 3 of 10 |

### What this does and does not show

- Some unusual sharing is real: 3.3% against 0.5% by chance. It is mostly among the largest providers, where it is 11.9%. That breakdown was seen after the result, so it is an observation, not a reason to change the rule.
- Four simple sharing measures with one simple model do not help find labelled providers. More complex graph patterns were not tested.
- The labels may reflect billing more than connections. Nobody has documented how they were assigned.
