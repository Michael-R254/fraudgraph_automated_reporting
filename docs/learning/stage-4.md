# Stage 4: signals and ranking

## What we built

Four warning signs, called signals, and a ranked list of simulated claims for a person to review. We then tested whether connections make that list better. They did where the simulator planted a network effect, and did not where it planted none.

## How it works

1. **Signals** (`signals/`). Each one looks at a claim and gives a result, a score, a plain reason and its evidence.
2. **Ranking** (`ranking/model.py`). A model turns claim details and signal scores into one score per claim.
3. **Comparison** (`ranking/compare.py`). Scores four rankings on the same practice tests, for both datasets. It then treats one practice group as new claims and sends the top 10% to a person.

| Signal | Flags a claim when |
| --- | --- |
| S1 | The confirmed share of its connected, checked claims is at least 3 times the usual rate |
| S2 | It is connected through people to at least 3 times the average number of claims, or has 1.5 times fewer connections than usual |
| S3 | There was an earlier claim on the same policy within a year |
| S4 | The claim is at least half the car's value |

## Results

| Ranking | PR-AUC, network | PR-AUC, no network |
| --- | --- | --- |
| 1. Claim amount | 0.048 | 0.052 |
| 2. Claim details | 0.172 | 0.104 |
| 3. Details and S2 | 0.195 | 0.104 |
| 4. Details, S2 and S1 | **0.326** | 0.103 |

PR-AUC measures how well fraud is put near the top. Picking at random would score about 0.05.

## Choices we made

| Choice | Why | Cost |
| --- | --- | --- |
| S1 uses training claims only | Using a tested claim's answer would be cheating | Many connected claims cannot be counted |
| S2 counts people, not garages, for "far more" | A popular garage should not get its customers flagged | It misses part of the planted effect |
| The ranking uses scores, not flags | A score holds more detail than yes or no | A claim can rank high with no flag |
| Leave out age and gender | Flagging people for either is hard to justify | Some accuracy, because the simulator links age to fraud |

## Limits

- The network effect is planted. This shows the method works, not that it catches real fraud.
- We had already seen stage 2 results on this data. The sealed final pair is the independent test.
- Most of the gain comes from S1, which needs past confirmed cases. A real insurer would have far fewer.
- On the network list of 147 claims, 107 are not fraud, and 92 have no signal flagged.
- As flags, S3, S4 and the "far more" part of S2 did not pick out fraud.

## Likely interview questions

**Explain one signal, including who it could wrongly flag.**
S1 looks at the claims connected to this one that have already been checked. If 5 of 19 are confirmed, that is 26%, against a usual 5%, so it is flagged. It could wrongly flag an honest customer whose garage was also used by others with confirmed cases. That is why the report gives an innocent explanation and a person decides.

**How do you know the gain is real and not a mistake?**
The same method added nothing on a second dataset with no planted effect. With scrambled answers, every ranking scored about the same as chance. S1 refuses to run if a claim being tested is on its checked list.

**Why leave out age and gender if they would improve the score?**
Flagging someone because of who they are is hard to justify, even if it is sometimes accurate. I accept a slightly weaker ranking and say so.
