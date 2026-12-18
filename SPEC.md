# Fraud graph project: problem specification

Dec 18, 2026 · @Mike

## Summary

This project builds a fraud triage system that ranks healthcare providers for review, shows the claims and connections behind each flag, and writes a report suited to the person who has to act on it.

**Problem.** Claims are usually judged one at a time, but organised fraud shows up in the connections between them: the same patients, physicians and billing patterns recurring across providers. Finding a suspicious connection is only half the job. An investigator also needs to see why a provider was flagged, what supports it, what might explain it innocently and what could not be checked.

**Approach.** Load public claims data into a Neo4j graph, calculate fraud signals in tested code, and lock the results into an evidence pack. A language model then words the reports but cannot create or change a fact. A person makes every decision.

**Origin.** The reporting design extends the dissertation *Beyond the Camera Trap* (Rollinson, 2026), which turned wildlife detections into auditable stakeholder reports. In its manual check, 36 of 40 AI image descriptions contained something the image did not support. That is why facts and wording are kept separate here.

## Users and research questions

The first release serves three readers, all working from the same evidence pack.

| Reader | Decision they make | What their report gives them |
| --- | --- | --- |
| Fraud investigator | Is this worth investigating, and where do I start? | Ranked reasons, claims and graph paths, innocent explanations, suggested checks |
| Claims handler | What do I do with this case now? | One-page plain-English summary and next action |
| Auditor or compliance | Was this flag fair and repeatable? | Data, rule, model and prompt versions, plus the human decision |

The project answers three questions:

1. **RQ1:** Do graph signals find potentially fraudulent providers that billing volume alone misses?
2. **RQ2:** Can generated reports stay fully traceable to the locked evidence?
3. **RQ3:** Do reports tailored to a reader support better decisions than one generic summary?

## Scope

**In the first release**

- One public healthcare claims dataset, loaded and checked
- A Neo4j graph, five signals and a provider ranking
- A billing-volume baseline to compare against
- Evidence packs, three report types and automatic checks
- An n8n workflow with human review and an audit log

**Later, if the first release works**

- A motor insurance version using simulated data
- Matching one person across messy names, phones and addresses
- A Databricks version of the data pipeline

**Out of scope**

- Deciding that any claim or provider is fraudulent
- Rejecting claims automatically
- Using private data, or naming real people
- Live production use

## Data

The main source is the Kaggle dataset [Healthcare Provider Fraud Detection Analysis](https://www.kaggle.com/datasets/rohitrox/healthcare-provider-fraud-detection-analysis). Its size and label figures below come from a [2026 preprint](https://www.preprints.org/manuscript/202611.2393) that studied it.

| Item | Value |
| --- | --- |
| Providers | 5,410 |
| Patients | 138,556 |
| Claims | 558,211 (40,474 inpatient, 517,737 outpatient) |
| Claim start dates | 27 Nov 2008 to 31 Dec 2009 |
| Providers labelled potentially fraudulent | 506 (9.35%) |

### Files and fields

Use the four training files. The separate test files have no fraud labels, so they cannot be used for evaluation. Confirm every field name against the real headers before writing the loader.

| File | Fields needed |
| --- | --- |
| Train labels | `Provider`, `PotentialFraud` |
| Train beneficiary | `BeneID`, `DOB`, `DOD`, chronic condition fields |
| Train inpatient | `ClaimID`, `BeneID`, `Provider`, claim dates, `InscClaimAmtReimbursed`, physician IDs, diagnosis and procedure codes |
| Train outpatient | As inpatient, without the admission fields |

### Graph model

| From | Relationship | To |
| --- | --- | --- |
| `Patient` | `HAS_CLAIM` | `Claim` |
| `Claim` | `BILLED_BY` | `Provider` |
| `Claim` | `ATTENDED_BY`, `OPERATED_BY`, `OTHER_PHYSICIAN` | `Physician` |
| `Claim` | `HAS_DIAGNOSIS` | `Diagnosis` |

- Each node type has a uniqueness constraint on its ID.
- Claims carry type, dates and amount. Every node and relationship carries `source_file` and `load_id`.
- Missing physicians stay missing. Never create a shared “Missing” node, because it would falsely connect thousands of claims.
- `PotentialFraud` is **not** stored in the graph. It lives in a separate file used only for training and evaluation.

### Known limits

- **Labels apply to providers, not claims.** A report can list claims that support a flag, but cannot call a claim fraudulent.
- **Nobody has documented how the labels were assigned.** Describe the data as a public benchmark, not confirmed fraud.
- **Billing volume is already a strong predictor.** Any graph result must be compared with it.
- **There are no phones, addresses, bank details or vehicles.** Those patterns need the motor version.
- **The licence and original source need checking** on the Kaggle page before anything is published.

### Motor extension

[iFraudSimulator](https://github.com/BavoDC/iFraudSimulator), an R package, generates motor claims linked to policyholders, garages, brokers and experts. Messy names, phones and addresses would have to be added for entity matching. Results on it show the method transfers, not that it catches real motor fraud.

## Architecture and technologies

```mermaid
flowchart TD
  N8N["n8n: starts runs, sends reports for review, returns the decision"] <--> LOAD
  subgraph PY["Python service: computes every fact, score and figure"]
    LOAD["Load and validate"] --> SIG["Signals and ranking"] --> PACK["Evidence pack (locked)"]
    PACK --> WRITE["Report writer"] --> CHECK["Automatic checks"] --> REP["Report files"]
  end
  LOAD --> NEO[("Neo4j: claims graph")]
  NEO --> SIG
  PACK --> PG[("PostgreSQL: evidence packs, audit log")]
  WRITE <--> LLM["LLM provider: wording only"]
  REP --> N8N
```

n8n coordinates the work but holds no fraud logic. The Python service does all calculation, so every rule can be tested and versioned.

| Technology | Job in this project | Why this choice |
| --- | --- | --- |
| Python | Loading, signals, ranking, reports | Strong testing and data tools |
| Neo4j Community Edition (local) | Claims graph | The full data exceeds the free cloud tier’s [200,000-node limit](https://neo4j.com/docs/aura/quotas-and-limits/) |
| Cypher | Signals and evidence paths | Readable and easy to audit |
| Neo4j Graph Data Science | Community detection and similarity | Optional; add only if plain Cypher is not enough |
| scikit-learn | Baseline and comparison models | Simple, explainable models first |
| FastAPI and Pydantic | Service endpoints and strict evidence-pack format | Gives n8n a clear interface to call |
| n8n, self-hosted | Triggers, routing, human approval | Visual workflows with human approval steps |
| LLM behind one small interface | Report wording | Lets Azure AI Foundry, Requesty or a local model be swapped in |
| PostgreSQL | Evidence packs, decisions, audit log | Reliable record kept separate from the graph |
| Jinja2 to HTML, then PDF | Report templates | Fixed layout, with model text escaped |
| Docker Compose | Runs every service together | One command to start |
| pytest and GitHub Actions | Tests and checks on each change | Proves the rules still hold |
| YAML | Thresholds and settings | No hidden numbers in code |

Pin exact versions when the project is set up, and confirm that each licence fits how the project will be shared.

## Requirements

### Fraud signals

Each signal returns a score, the claims and paths behind it, and a plain reason. Thresholds live in YAML.

| ID | Signal | What it looks for | Innocent explanation to show |
| --- | --- | --- | --- |
| S1 | Near-duplicate claims | Same patient and matching codes within a short window | Follow-up care or a corrected claim |
| S2 | Unusual patient sharing | More patients in common than two providers’ sizes would predict | Same area, referrals or sister clinics |
| S3 | Physician bridges | Physicians linking unusually many providers or tight clusters | Locum or multi-site work |
| S4 | Claims after death | Service dates later than the patient’s recorded death | Date error, or only the month recorded |
| S5 | Billing outlier | Billing far above providers of similar size and case mix | Specialist or high-need patients |

S5 does not need a graph. Keep it separate when testing what the graph adds. For S4, first check how precise the death dates are.

### Functional requirements

| ID | The system must | Accepted when |
| --- | --- | --- |
| F1 | Load and validate the source files | Row counts match, and rejected rows are listed with reasons |
| F2 | Build the graph repeatably | Loading twice creates no duplicates |
| F3 | Calculate S1 to S5 | Each passes tests on small hand-checked examples |
| F4 | Rank providers for review | The same data and settings give the same order |
| F5 | Create a locked evidence pack per provider | Any change creates a new version |
| F6 | Generate three report types from one pack | Every shared figure matches across all three |
| F7 | Reject unsupported wording | Uncited sentences, unknown IDs and changed numbers are all blocked |
| F8 | Still produce a report if the LLM fails | Figures and evidence appear, with a clear “summary unavailable” note |
| F9 | Route reports for human review in n8n | Confirm, dismiss and request-more-information all work |
| F10 | Record every run and decision | A past flag can be reproduced from the log |

### Evidence pack

The example below uses invented values.

```json
{
  "pack_id": "EP-000123-v1",
  "provider_id": "PRV00000",
  "status": "potential_needs_review",
  "rank": 12,
  "versions": {"data": "load-01", "rules": "1.0", "model": "1.0"},
  "signals": [
    {
      "id": "S2-01",
      "type": "patient_sharing",
      "score": 0.91,
      "reason": "Shares more patients with PRV11111 than expected",
      "facts": {"shared_patients": 38, "expected": 6},
      "claim_ids": ["CLM001", "CLM002"],
      "innocent_explanations": ["Sister clinics", "Same local area"]
    }
  ],
  "not_checked": ["Provider address is not in the data"],
  "human_decision": null
}
```

### Rules that always apply

- Code computes every number. The LLM never queries the graph, calculates or decides a rank.
- Every generated sentence cites an evidence ID. A citation proves the source exists, not that the wording is right, so samples are still checked by hand.
- Reports say “potential” or “needs review”, never “fraudulent” or “guilty”.
- “Nothing found” and “could not check” are always shown as different results.
- Data values and LLM output are treated as untrusted text and escaped before display.
- Secrets and raw data never enter the Git repository.

### Governance

Keep a short model document, a mock data protection impact assessment (DPIA) and a decision log in the repository. They show the project was designed for a regulated setting; they do not make it compliant.

## Evaluation

### Detection (RQ1)

The number to beat is billing volume. In the [2026 preprint](https://www.preprints.org/manuscript/202611.2393), ranking providers by total reimbursement scored 0.938 ROC-AUC and 0.688 PR-AUC with no training.

Compare four versions on identical splits:

1. Total reimbursement only
2. Ordinary provider features, including S5
3. Graph signals only (S1 to S4)
4. Ordinary features plus graph signals

- Hold out 20% of providers before exploring the labels, and open that set once at the end.
- Use repeated five-fold cross-validation on the rest, and report the spread as well as the average.
- Keep each provider wholly in training or test. Never use a neighbour’s fraud label as a signal.
- Report PR-AUC, ROC-AUC and how many labelled providers appear in the top 10%.
- **Main test:** repeat the comparison among providers with similar claim volumes. This shows whether the graph finds more than size.

### Reports (RQ2)

Check at least 100 generated sentences by hand across at least 20 reports, including providers without a fraud label. Mark each as supported, partly supported or unsupported.

### Readers (RQ3)

Ask 5 to 8 people to judge cases using a tailored report and a generic summary. Change the order between people, and include cases with a likely innocent explanation. Record the decision, the time taken, confidence and what they relied on. A group this small gives usability insight, not statistical proof. Check whether ethics approval is needed if the results will support academic work.

## Hoped-for outcomes

These targets are proposals to confirm before building.

| Outcome | Target |
| --- | --- |
| Graph adds detection value | Version 4 beats version 2 on PR-AUC in size-matched groups, by more than the variation between splits |
| Figures are trustworthy | No wrong numbers or unknown evidence IDs in published reports |
| Wording is trustworthy | At least 95% of checked sentences fully supported |
| Results are repeatable | The same inputs reproduce the same ranking and evidence pack |
| Reports are useful | Most testers can state why a provider was flagged and one reason it may be innocent |
| Project is easy to inspect | A new user can run a small demo from the README |

If the graph does not beat the baseline, the project still succeeds by reporting that clearly and showing whether graph evidence helps people understand a case.

**Finished portfolio pieces**

- A working repository with a one-command demo
- Three sample reports for one provider
- A short results write-up, including what did not work
- A five-minute demo following one case from data to decision

## Risks

| Risk | Response |
| --- | --- |
| The graph adds nothing beyond billing volume | Test this in stage 2, before building the reports |
| Labels are unreliable or favour large billers | State the limit and use size-matched tests |
| Fraud labels leak into the signals | Store labels separately and add a test that blocks access |
| A polished report makes a weak case look strong | Show innocent explanations and gaps near the top |
| The graph is slow on a laptop | Develop on 200 whole providers with all their claims, then scale up |
| The project grows too large | Finish the healthcare version before starting motor |

## Build stages for the roadmap

Each stage ends with a check that must pass before the next begins.

1. **Set up the repository.** Docker Compose, settings, tests and a `CLAUDE.md` file holding the rules above. *Check: every service starts and the tests run.*
2. **Check the data and baseline.** Profile the files, set aside the held-out providers, reproduce the billing baseline, and measure patient and physician sharing. *Check: decide whether the graph has enough to find.*
3. **Build the graph.** Constraints, repeatable loading and data checks. *Check: graph counts match the source files.*
4. **Build the signals and ranking.** Add S1 to S5 one at a time, with tests. *Check: the four versions are compared.*
5. **Lock the evidence.** Evidence-pack format, versions and audit log. *Check: one past flag can be reproduced exactly.*
6. **Generate the reports.** Investigator first, then handler and audit. *Check: deliberately wrong text is blocked.*
7. **Connect n8n.** Trigger, review, decision and logging. *Check: one case runs from data to decision.*
8. **Evaluate and publish.** Held-out test, sentence checks, reader test, README and demo. *Check: each outcome has a recorded result, good or bad.*

## Decisions still open

- [ ] What is the deadline, and how many hours a week are available?
- [ ] Which LLM provider and monthly budget will be used?
- [ ] How much memory does the development computer have for Neo4j?
- [ ] Does the dataset licence allow sample data to sit in a public repository?
- [ ] Who can take part in the reader test?
- [ ] Can any dissertation code be reused, and is it yours to publish?

## Sources

- [Preprint on the healthcare provider fraud benchmark, 2026](https://www.preprints.org/manuscript/202611.2393): dataset size, labels and baseline results
- [Graph-based gradient boosting for insurance fraud](https://arxiv.org/pdf/2510.05676): earlier use of this dataset as a graph
- [An engine to simulate insurance fraud network data](https://arxiv.org/html/2308.11659v2): the motor simulator
- [Neo4j AuraDB limits](https://neo4j.com/docs/aura/quotas-and-limits/): free-tier size
- Rollinson, M. (2026), *Beyond the Camera Trap*: reporting design and hallucination findings
