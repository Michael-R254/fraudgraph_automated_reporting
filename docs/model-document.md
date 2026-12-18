# Model document

Starter page. Sections are filled in as each stage produces a result.

- **Purpose:** rank healthcare providers for human review. It does not decide that fraud occurred.
- **Not for:** rejecting claims, live use, or judging real people.
- **Data:** see [data-notes.md](data-notes.md).
- **Method:** to be written in stage 4.
- **Results:** the baseline is below. More results follow in stages 2, 4 and 8, including poor ones.
- **Known limits:** labels apply to providers, not claims, and nobody has documented how they were assigned.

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
