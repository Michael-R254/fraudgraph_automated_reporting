# Results

Every result is from simulated data. A person decides what happens to a claim.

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
