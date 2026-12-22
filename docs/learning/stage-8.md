# Stage 8: evaluating and publishing

## What we built

The final checks of the project, and an honest record of them. A one-command demo (8.1). One look at a sealed final pair of datasets (8.2). A check of 101 LLM sentences (8.3). A reader test, designed but not run, and the write-up (8.4). All data is simulated.

## How it works

1. **Demo** (`reports/demo.py`). Shows saved results, checks four locked packs and writes four reports. It needs no Docker, passwords or LLM. GitHub runs it on a clean computer after every push.
2. **Final test** (`ranking/final_test.py`). Repeats the stage 4 comparison on seed 49, which had never been looked at. The rules were committed first, and the code refuses to open the answers a second time.
3. **Sentence check** (`reports/sentence_check.py`). Code picks claims at random, has the LLM write summaries, and makes a sheet. A person marks each sentence against the evidence it cites. The assistant marked them, at the owner's choice.
4. **Reader test** (`reports/reader_test.py`, `templates/generic.html`). Code picks four cases and makes each in two versions: the investigator report, and a generic version with the same facts but no tailoring. It was designed and made ready, but not run.
5. **Write-up.** `docs/results.md` gives every hoped-for outcome in SPEC.md, its target, the result and whether it was met. `docs/dpia-mock.md` thinks through the privacy risks as if the data were real.

## Words to know

| Word | Meaning here |
| --- | --- |
| Sealed test | Data kept unopened until the end, like an exam paper. Seed 49 was ours |
| Pre-registration | Writing down the rules before seeing results, such as decisions 48, 49 and 51 |
| Tailored report | Written for one reader's job, such as the investigator report with its suggested checks |
| Counterbalancing | Swapping which version each reader sees, so a difference comes from the version, not the claim |
| DPIA | A data protection impact assessment: who could be harmed by the system, and how the risk is reduced |

## What we found

- **Final test:** the rule was met again, but the network gain halved (PR-AUC +0.069 against +0.154 in development). Connections alone added almost nothing (+0.004). Confirmed cases did the work.
- **Sentences:** 98 of 101 were fully supported (97.0%), above the 95% target. None added anything to the evidence. The assistant checked them, not a person.
- **Reader test:** not run. RQ3 has no answer.
- **Summary table:** five of the six outcomes are met with a "but", such as "yes on a clean computer, but no new person has tried it". Only "connections do not help when there is no effect" is a plain yes.

## Choices we made

| Choice | Why | Cost |
| --- | --- | --- |
| Open the final pair once, from committed code | A second look would let us tune to it | One pair is one test, and the result was weaker |
| Generic version made by code, not an LLM | Only the tailoring differs, so any difference has one cause | It is close to the investigator report, so readers may see little difference |
| Readers scored on "why is it on the list", not on the fraud answer | Readers cannot know the simulated answer | It measures understanding, not decision quality |
| Mark RQ2 and RQ3 as open rather than fill the gap | An AI check or a self-test is weaker than what the spec asks | Two of the three research questions are only partly answered |

## Limits

- RQ3 was not run. The pages and sheets are ready in `output/reader_test/`, so it can be run later under decision 51.
- The sentence check was done by the assistant. An AI marking an AI shares its blind spots.
- No new person has tried the demo. It is only known to run on a clean computer.
- The DPIA is practice. It is not legal advice, and no real data was used.

## Likely interview questions

**Your final result was weaker than development. Is that a problem?**
No, it makes the project more believable. The rules were written down first, the data was opened once, and I reported what came out. The development pair had been studied for days, so part of its gain was luck.

**Did you test the reports with users?**
I designed the test and fixed its rules in advance: four cases, two versions, swapped between readers, scored against a list made by code. I did not run it, because I had no readers. That is the next step, and nothing needs to change to run it.

**What is the biggest risk if this were used on real claims?**
Suspicion by association. S1 and S2 can bring a person or garage under notice because of other people's claims. Each signal shows an innocent explanation and a person decides, but someone could still over-trust a ranked list.
