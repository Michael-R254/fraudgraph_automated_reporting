# Stage 2: checking the data and the idea

## What we built

A fair test of one question: does knowing who a claim is connected to help find fraud? We asked it before building the graph, so a "no" would cost little.

## How it works

1. **Load** (`ingest/load.py`). Reads the claims and links, lists bad rows with reasons, and refuses any file with an unknown column, because it could hold the fraud answers.
2. **Split** (`ranking/split.py`). Hides a fifth of the claims, trains on the rest and tests on the hidden ones. Every claim gets a turn at being hidden, and this is repeated 10 times. A policyholder's claims always stay together.
3. **Baseline** (`ranking/baseline.py`). Scores claim amount alone, then 14 details from the claim form.
4. **Connections** (`ranking/quick_links.py`). Adds the number of connected claims, the number connected through a person, and the share confirmed as fraud.

## What we found

All motor data is simulated. Scores are PR-AUC: higher is better, and random ranking scores about 0.05.

| Study | Without connections | With connections | Rule said |
| --- | --- | --- | --- |
| Healthcare: public claims | 0.683 | 0.681 | Stop and rethink |
| Motor, network effect planted | 0.172 | 0.331 | Continue |
| Motor, no network effect | 0.104 | 0.104 | (Continue needs both motor results) |

The healthcare study asked whether sharing patients and physicians helped beyond billing volume. It did not, so we did not build that graph. We could not tell whether the method had failed or there was nothing to find. The motor data answers that, because we know what was planted.

## Words to know

| Word | Meaning here |
| --- | --- |
| Baseline | The simple score that connections must beat |
| PR-AUC | One number for how well fraud is pushed to the top of the list |
| Logistic regression | A model that adds up weighted clues into one score |
| Leak | When an answer reaches the model by accident and makes it look too good |
| Planted effect | A pattern the simulator adds on purpose |

## Choices we made

| Choice | Why | Cost |
| --- | --- | --- |
| Fix the rule, inputs and measures first | We could not bend them to fit the result | No tuning, so the score may not be the best possible |
| Put number of people and "has a broker" in the baseline | Connections cannot win by counting names on the form | A smaller gain |
| Ignore links between one policyholder's claims | Training would get a clue that testing never has | Loses about 2.5% of connected pairs |
| Leave out age and gender | Flagging people for either is hard to justify | Some accuracy |

## Limits

- Our measures closely match how the simulator plants its effect. We recovered a known pattern. We did not show that graphs catch real fraud.
- Most of the gain needs confirmed cases, and we assume 80% of claims have a known answer. A real insurer would know far fewer.
- There are no calendar dates, so connected claims may include later ones.
- The 10 repeats reuse the same claims. The independent test is the sealed pair, seed 49, which stays closed until stage 8.

## Likely interview questions

**Why test on data where the right answer is "nothing"?**
A method that finds a pattern everywhere is useless. Connections added 0.159 where the effect was planted and nothing where it was not. If answers were leaking, I would expect a gain in both.

**How could a neighbour's answer leak, and how did you stop it?**
The share of connected claims that are fraud uses answers. If it included a hidden claim's answer, the model would be marked on something it had already seen. So it is recalculated for each test from training answers only, and never includes the claim's own answer. Tests check both.

**Your first study failed. Why tell people?**
The stop rule was agreed in advance, and it said stop. Reporting it shows the rule was real, and it is why the second study includes a dataset with nothing to find.
