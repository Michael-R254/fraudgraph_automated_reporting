# Mock data protection impact assessment

Practice document. It shows how the risks would be considered. It does not make the project compliant, and it is not legal advice. A real assessment would be led by the insurer's data protection officer, under the law that applies to it, such as the UK or EU GDPR.

**Today, no real person's data is used.** Every claim, policyholder, garage and broker is made up by a simulator. This document asks what would matter if the same design were used on real claims.

## 1. What data is used, and why

| Data | Used for | In this project |
| --- | --- | --- |
| Claim details: amount, timing, police involved, number of other people named | The ranking, and signals S3 and S4 | Simulated |
| Policy and car: contracts held, bonus-malus level, cover type, car age and value | The ranking, and S4 | Simulated |
| Links: the garage, broker, policyholder and other people on each claim | The graph, and signals S1 and S2 | Simulated. Names are replaced by codes, such as `Person 0001`, and reports show codes only |
| Fraud answers for training claims | Training the ranking, and S1's "confirmed in the simulated data" | Simulated. Kept in `data/labels/`, never in the graph or a report |
| Age and gender | Nothing. Left out of the ranking | In the files, never used |
| Reviewers' initials and notes | Recording each human decision | Typed in by the reviewer |
| Reader test answers | Comparing two report layouts (RQ3) | Reader codes R1 to R8. No names |

**Why each part is needed.** The ranking puts claims in order so a person looks at the most unusual ones first. Links are needed because fraud can involve more than one claim. Decisions are kept so an auditor can see who decided what.

**What a real version would add to the risk.** Real links would name third parties: other drivers, passengers and witnesses. A flag suggests a possible offence, and data about offences usually has extra legal protection. This would need checking before any real use.

## 2. Who could be affected by a wrong flag

- **An honest claimant whose claim ranks high.** The claim gets a closer look, and may take longer. The system never rejects or delays a claim itself, but a person acting on a flag could.
- **People linked to a flagged claim.** S1 and S2 look at connections, so a person, garage or broker can be noticed because of other claims, not their own. This is the main risk of a graph method: suspicion by association.
- **Busy garages and brokers.** They are linked to many claims, so some links to confirmed cases are expected by chance.
- **Repeat claimants.** S3 notices a second claim within a year. Bad luck or high mileage can cause this.
- **People with older or cheaper cars.** S4 compares the claim with the car's value. Repairs to an old car can cost more than it is worth.
- **People with fewer contracts.** In the model for the practice group studied in stage 4, number of contracts carried the most weight, and fewer contracts meant a higher score. This may stand in for something else about a person, such as being a newer or younger customer. That has not been tested.

A missed flag also has a cost, but it falls mostly on the insurer and its other customers, not on one person.

## 3. Risks, and how each is reduced

| Risk | How it is reduced | What is still open |
| --- | --- | --- |
| A flag is treated as a finding | Every report says a person decides. Reports never say "fraudulent" or "guilty", and tests check this. The handler's next action never suggests rejecting or delaying a claim | People may still over-trust a ranked list |
| Suspicion by association | Each signal shows a possible innocent explanation. The connections table says that a connection does not mean anyone did anything wrong. "Confirmed" always says "in the simulated data" | Each signal has one fixed innocent explanation, which may not fit. For claim `3120_12` it does not |
| Unfair treatment by age or gender | Both are left out of the ranking, at a known cost in accuracy | Other details, such as number of contracts, could stand in for them. Not tested |
| An LLM makes up a fact | Code works out every number. The LLM only words facts from a locked pack, and code checks every sentence and every word in it (decision 59). A report still works without it | Words from the evidence can still be put together wrongly |
| Fraud answers leak into the graph or a report | The loader refuses answer columns. S1 uses only training claims' answers. Tests check both | None known |
| Evidence is changed after a flag | Packs are locked with a fingerprint, and Postgres refuses edits and deletions | The database account is an administrator and could switch that protection off |
| Data is seen by the wrong people | Everything runs on one computer. The API, n8n and the LLM listen only to it. Passwords live in `.env`, which Git never holds. Data never enters Git, except two small demo files | Reading reports needs no key, so any program on the computer can read them. The review form has no login. A login must be added before it is ever shared |
| A wrong flag cannot be explained | Every report shows the reasons, the evidence and their IDs. An auditor can rebuild an old flag | A flag can only be rebuilt by the code it was made with |

## 4. Where a person makes the decision

- **The system only orders claims.** It picks the top 10% of new claims for a person to review. It does not decide anything about a claim.
- **A person decides each listed claim** in the n8n review form: pass it to an investigator, take no further action, or request more information. They must give their initials and a note.
- **n8n only passes the case on.** All flag logic is tested Python code. n8n holds none.
- **Changing one's mind adds a new decision.** The old one is kept, so the record shows what happened.
- **One automated step remains.** Claims below the cut-off are not reviewed by a person at all. That affects whether a claim gets a closer look, not whether it is paid. Under real use, whether this counts as an automated decision about a person would need checking.

## 5. What is kept, for how long, and who can see it

| What | Where | For how long | Who can see it |
| --- | --- | --- | --- |
| Simulated claims, links and answers | `data/` on the owner's computer, never in Git | Until deleted by the owner | The owner |
| The graph | Neo4j in Docker, on the owner's computer | Until the volume is deleted | The owner |
| Runs, evidence packs and decisions | Postgres in Docker. Edits and deletions are refused | Permanent by design | The owner, and any program on the computer that can reach the reports |
| Reports | Made again on request | Not kept, apart from test outputs in `output/` | The owner |
| LLM summaries, passed or blocked | `output/verification/log.jsonl`, never in Git (decision 59) | Until deleted by the owner | The owner |
| Reader test answers | `output/reader_test/`, never in Git. Reader codes only | Until the write-up is done, then the owner may delete them | The owner |

**What real use would need.** Permanent records suit an audit trail but clash with keeping personal data no longer than needed, and with a person's right to have data corrected or erased. A real version would need a retention period set by policy, a way to remove a person's data while keeping a record that a flag existed, and a login for every reviewer instead of typed initials.
