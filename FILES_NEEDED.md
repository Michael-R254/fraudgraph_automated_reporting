# Files, accounts and keys needed

Tick an item only after the file has been opened and checked, or the account or key has been shown to work.
Never put a password or key in this file or in chat. Keys go in `.env` only.

## Needed for stages 1 and 2

- [x] **`.env` with two database passwords** (required, stage 1). Both logins tested in task 1.1
  - Why: Neo4j and Postgres will not start without them.
  - Where from: copy `.env.example`, then choose two different passwords.
  - Save to: `.env` in the project folder.
- [x] **Kaggle account** (no longer needed: the files have been downloaded)
  - Why: Kaggle may ask you to sign in before downloading.
  - Where from: https://www.kaggle.com
  - Save to: nothing to save.
- [x] **Training labels CSV** (required, stage 2)
  - Why: lists which providers are labelled potentially fraudulent. Used only for training and evaluation.
  - Where from: the [dataset page](https://www.kaggle.com/datasets/rohitrox/healthcare-provider-fraud-detection-analysis). The training file whose name mentions no beneficiary, inpatient or outpatient data.
  - Save to: `data/labels/`
- [x] **Training beneficiary CSV** (required, stage 2)
  - Why: patient birth and death dates, and chronic conditions.
  - Where from: same page.
  - Save to: `data/raw/`
- [x] **Training inpatient CSV** (required, stage 2)
  - Why: hospital-stay claims.
  - Where from: same page.
  - Save to: `data/raw/`
- [x] **Training outpatient CSV** (required, stage 2)
  - Why: all other claims.
  - Where from: same page.
  - Save to: `data/raw/`
- [x] **Dataset licence**: CC0: Public Domain (required, stage 2)
  - Why: decides whether any sample data can be shared publicly.
  - Where from: the licence shown on the same Kaggle page.
  - Save to: recorded in `docs/data-notes.md`.

The four training files were checked on 18 December 2026. Results are in `docs/data-notes.md`.
The dataset's test files are not needed, because they have no labels.

## Needed later

- [ ] **LLM provider, monthly limit and API key** (required for generated wording, stage 6)
  - Why: words the reports. Reports still work without it, with a "summary unavailable" note.
  - Where from: the provider you choose.
  - Save to: `.env`, as `LLM_API_KEY`.
- [ ] **n8n owner login** (required, stage 7)
  - Why: n8n runs on your computer and asks you to create a login on first use.
  - Where from: you choose it.
  - Save to: your password manager.
- [ ] **5 to 8 people for the reader test** (required for RQ3, stage 8)
  - Why: to compare tailored reports with a generic summary.
  - Where from: people you know.
  - Save to: nothing to save. Do not record names in the repository.
- [ ] **Dissertation report code or templates** (optional, stage 6)
  - Why: could save time, if it is yours to publish.
  - Where from: your own files.
  - Save to: agree a place before copying anything in.
