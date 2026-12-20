# Stage 6: generating the reports

## What we built

Three reports from one locked evidence pack: for an investigator, a claims handler and an auditor. A language model (LLM) on the owner's computer can word a short summary. Plain code checks every sentence before anyone sees it.

## How it works

1. **Report** (`reports/render.py`). Fills three templates from the same pack, so every shared figure matches. This needs no LLM.
2. **Choose** (`plan` in `reports/llm.py`). Code picks what the summary must cover: flagged signals, then what raised the score, then an innocent explanation.
3. **Word.** The LLM writes one sentence for each item. It sees only those items.
4. **Check** (`reports/check.py`). Each sentence is compared with the evidence it cites. One failure blocks the whole summary. The LLM gets three attempts.
5. **Fall back.** With no summary, the report says why and shows all the evidence.

## Words to know

| Word | Meaning here |
| --- | --- |
| LLM | A program that writes text by predicting likely words. It can sound sure and be wrong |
| Prompt | The instructions we give it. The auditor report shows the prompt's version |
| Hallucination | Text that sounds right but is made up, such as 9,863.77 for a car value of 13,863.77 |
| Template | A page with gaps that code fills in |

## What we found

The agreed test used the top 20 claims from each dataset, after the prompt and checker were frozen. All data is simulated.

| | Network | No network |
| --- | --- | --- |
| Summaries that passed within three attempts | 20 of 20 | 20 of 20 |
| Passed on the first attempt | 14 | 4 |

The agreed minimum was 20 of 40. **Passing is not the same as being useful.** Of the 174 sentences, 85 copied the item they were given almost word for word, and 20 of the 40 summaries were copied entirely. Code alone could have written much the same thing.

**Practice runs changed the design.** They used claims outside the test.

- Left to choose, the model listed the claim number, amount and car value. Every check passed, and the summary was useless. Now code chooses.
- Given both halves of signal S2, it once blamed the wrong one, and the checker passed it. Now it sees only the half that set off the flag.

## Choices we made

| Choice | Why | Cost |
| --- | --- | --- |
| Check wording with plain code, not another LLM | The rules are exact, repeatable and easy to explain | It cannot judge meaning |
| Drop the whole summary if one sentence fails | What is left could mislead | Some good wording is lost |
| A small model on the owner's computer | Free, and no evidence leaves it | Stiff English, such as "Contracts the policyholder has is 1" |

## Limits

- The checker cannot catch a false meaning that uses real numbers and a real ID.
- An assistant read the 174 test sentences and found no false meaning. That is not the hand check the spec asks for, which is task 8.3.
- Summaries are not saved in the database. Making a report again asks the LLM again.
- The test covers the top of each list, where most claims look alike.

## Likely interview questions

**Why not let the LLM decide whether a claim looks like fraud?**
It can make things up, and nobody could trace why it decided. Code works out every number and picks the evidence. The LLM only words it, and a person decides.

**What can your citation check not catch?**
Meaning. "This garage is well known for problems", with a real ID, would pass. That is why people also check sentences by hand, and why the evidence is always shown below the summary.

**Was the LLM worth adding?**
Only a little, so far. The summaries were accurate, but they stayed close to the wording we supplied, so a template would do nearly as well. The useful part is the checker, which would let us try a better model safely.
