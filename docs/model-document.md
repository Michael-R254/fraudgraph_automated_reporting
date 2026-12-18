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
